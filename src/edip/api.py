from __future__ import annotations

import csv
import io
import uuid
from typing import Any

import httpx
from fastapi import Depends, FastAPI, File, Query, Request, UploadFile
from fastapi.responses import ORJSONResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from edip.db import engine, get_session
from edip.models import Base, Dataset, Ingestion, Record
from edip.pipeline import run_pipeline
from edip.schemas import DatasetResponse, ErrorResponse, IngestJsonRequest, IngestRemoteRequest, IngestionResponse, RecordResponse
from edip.validation import ValidationError, validate_records


app = FastAPI(title="Enterprise Data Ingestion & Processing Platform")


@app.on_event("startup")
async def _startup() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


@app.middleware("http")
async def add_request_id(request: Request, call_next):
    request_id = str(uuid.uuid4())
    request.state.request_id = request_id
    response = await call_next(request)
    response.headers["X-Request-Id"] = request_id
    return response


@app.exception_handler(ValidationError)
async def validation_error_handler(request: Request, exc: ValidationError):
    return ORJSONResponse(
        status_code=422,
        content=ErrorResponse(request_id=request.state.request_id, detail=exc.message).model_dump(),
    )


@app.get("/datasets", response_model=list[DatasetResponse])
async def list_datasets(session: AsyncSession = Depends(get_session)):
    result = await session.execute(select(Dataset).order_by(Dataset.created_at.desc()))
    datasets = result.scalars().all()
    return [DatasetResponse(name=d.name, source=d.source) for d in datasets]


@app.get("/records", response_model=list[RecordResponse])
async def query_records(
    dataset: str = Query(min_length=1, max_length=128),
    symbol: str | None = None,
    date: str | None = None,
    limit: int = Query(default=100, ge=1, le=1000),
    session: AsyncSession = Depends(get_session),
):
    stmt = select(Record).where(Record.dataset == dataset)
    if symbol:
        stmt = stmt.where(Record.symbol == symbol.strip().upper())
    if date:
        stmt = stmt.where(Record.date == date)
    stmt = stmt.limit(limit)

    result = await session.execute(stmt)
    rows = result.scalars().all()
    return [
        RecordResponse(id=r.id, dataset=r.dataset, symbol=r.symbol, date=r.date, processed=r.processed)
        for r in rows
    ]


async def _get_or_create_dataset(session: AsyncSession, dataset: str, source: str) -> Dataset:
    existing = await session.execute(select(Dataset).where(Dataset.name == dataset))
    ds = existing.scalar_one_or_none()
    if ds is not None:
        return ds

    ds = Dataset(name=dataset, source=source)
    session.add(ds)
    await session.flush()
    return ds


async def _persist_records(session: AsyncSession, dataset: str, raw_records: list[dict[str, Any]], processed_records: list[dict[str, Any]]) -> None:
    to_add: list[Record] = []
    for raw, processed in zip(raw_records, processed_records, strict=True):
        symbol = processed.get("symbol")
        symbol_value = symbol if isinstance(symbol, str) else None
        date_value = processed.get("date")
        date_value = date_value if isinstance(date_value, str) else None
        to_add.append(
            Record(dataset=dataset, symbol=symbol_value, date=date_value, raw=raw, processed=processed)
        )

    session.add_all(to_add)


@app.post("/ingest/json", response_model=IngestionResponse)
async def ingest_json(payload: IngestJsonRequest, session: AsyncSession = Depends(get_session)):
    validate_records(payload.records)
    processed = run_pipeline(dataset=payload.dataset, source=payload.source, mode="json", records=payload.records)

    ds = await _get_or_create_dataset(session, payload.dataset, payload.source)
    ingestion = Ingestion(dataset_id=ds.id, mode="json", record_count=len(payload.records), status="completed")
    session.add(ingestion)
    await session.flush()

    await _persist_records(session, payload.dataset, payload.records, processed)
    await session.commit()

    return IngestionResponse(ingestion_id=ingestion.id, dataset=payload.dataset, record_count=len(payload.records), status="completed")


@app.post("/ingest/csv", response_model=IngestionResponse)
async def ingest_csv(
    dataset: str = Query(min_length=1, max_length=128),
    source: str = Query(min_length=1, max_length=256),
    file: UploadFile = File(...),
    session: AsyncSession = Depends(get_session),
):
    raw = await file.read()
    text = raw.decode("utf-8", errors="replace")

    reader = csv.DictReader(io.StringIO(text))
    records: list[dict[str, Any]] = [dict(row) for row in reader]

    validate_records(records)
    processed = run_pipeline(dataset=dataset, source=source, mode="csv", records=records)

    ds = await _get_or_create_dataset(session, dataset, source)
    ingestion = Ingestion(dataset_id=ds.id, mode="csv", record_count=len(records), status="completed")
    session.add(ingestion)
    await session.flush()

    await _persist_records(session, dataset, records, processed)
    await session.commit()

    return IngestionResponse(ingestion_id=ingestion.id, dataset=dataset, record_count=len(records), status="completed")


def _extract_json_path(data: Any, path: str | None) -> list[dict[str, Any]]:
    if path is None:
        if isinstance(data, list):
            return data  # type: ignore[return-value]
        raise ValidationError("remote JSON must be a list, or provide json_path")

    current: Any = data
    for part in path.split("."):
        if not isinstance(current, dict) or part not in current:
            raise ValidationError(f"json_path not found: {path}")
        current = current[part]

    if not isinstance(current, list):
        raise ValidationError("json_path must point to a list")
    return current  # type: ignore[return-value]


@app.post("/ingest/remote", response_model=IngestionResponse)
async def ingest_remote(payload: IngestRemoteRequest, session: AsyncSession = Depends(get_session)):
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.get(payload.url)
        resp.raise_for_status()
        data = resp.json()

    records = _extract_json_path(data, payload.json_path)
    validate_records(records)
    processed = run_pipeline(dataset=payload.dataset, source=payload.source, mode="remote", records=records)

    ds = await _get_or_create_dataset(session, payload.dataset, payload.source)
    ingestion = Ingestion(dataset_id=ds.id, mode="remote", record_count=len(records), status="completed")
    session.add(ingestion)
    await session.flush()

    await _persist_records(session, payload.dataset, records, processed)
    await session.commit()

    return IngestionResponse(ingestion_id=ingestion.id, dataset=payload.dataset, record_count=len(records), status="completed")
