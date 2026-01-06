from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol


@dataclass
class PipelineContext:
    dataset: str
    source: str
    mode: str
    now_iso: str


class Step(Protocol):
    name: str

    def run(self, ctx: PipelineContext, records: list[dict[str, Any]]) -> list[dict[str, Any]]: ...


class NormalizeStep:
    name = "normalize"

    def run(self, ctx: PipelineContext, records: list[dict[str, Any]]) -> list[dict[str, Any]]:
        normalized: list[dict[str, Any]] = []
        for record in records:
            out = {str(k).strip().lower(): v for k, v in record.items()}
            out["dataset"] = ctx.dataset
            out["ingested_at"] = ctx.now_iso
            normalized.append(out)
        return normalized


class DeriveFieldsStep:
    name = "derive_fields"

    def run(self, ctx: PipelineContext, records: list[dict[str, Any]]) -> list[dict[str, Any]]:
        processed: list[dict[str, Any]] = []
        for record in records:
            out = dict(record)

            symbol = out.get("symbol")
            if isinstance(symbol, str):
                out["symbol"] = symbol.strip().upper()

            price = out.get("price")
            if isinstance(price, str):
                try:
                    out["price"] = float(price)
                except ValueError:
                    pass

            processed.append(out)
        return processed


def build_default_pipeline() -> list[Step]:
    return [NormalizeStep(), DeriveFieldsStep()]


def run_pipeline(dataset: str, source: str, mode: str, records: list[dict[str, Any]], steps: list[Step] | None = None) -> list[dict[str, Any]]:
    if steps is None:
        steps = build_default_pipeline()

    ctx = PipelineContext(dataset=dataset, source=source, mode=mode, now_iso=datetime.utcnow().isoformat())

    current = records
    for step in steps:
        current = step.run(ctx, current)
    return current
