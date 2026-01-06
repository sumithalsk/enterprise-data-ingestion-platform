from __future__ import annotations

from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, Field


class IngestJsonRequest(BaseModel):
    dataset: str = Field(min_length=1, max_length=128)
    source: str = Field(min_length=1, max_length=256)
    records: list[dict[str, Any]] = Field(min_length=1)


class IngestRemoteRequest(BaseModel):
    dataset: str = Field(min_length=1, max_length=128)
    source: str = Field(min_length=1, max_length=256)
    url: str
    json_path: str | None = None


class IngestionResponse(BaseModel):
    ingestion_id: int
    dataset: str
    record_count: int
    status: Literal["completed", "failed"]


class DatasetResponse(BaseModel):
    name: str
    source: str


class RecordResponse(BaseModel):
    id: int
    dataset: str
    symbol: str | None
    date: str | None
    processed: dict


class ErrorResponse(BaseModel):
    request_id: str
    detail: str
