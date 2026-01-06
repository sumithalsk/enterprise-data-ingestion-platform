from __future__ import annotations

from typing import Any


class ValidationError(Exception):
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


def validate_records(records: list[dict[str, Any]]) -> None:
    if not records:
        raise ValidationError("records must not be empty")

    for idx, record in enumerate(records):
        if not isinstance(record, dict):
            raise ValidationError(f"record[{idx}] must be an object")

        # Minimal enterprise-style checks; allow partial data.
        if "symbol" in record and record["symbol"] is not None and not isinstance(record["symbol"], str):
            raise ValidationError(f"record[{idx}].symbol must be a string")

        if "date" in record and record["date"] is not None and not isinstance(record["date"], (str,)):
            raise ValidationError(f"record[{idx}].date must be a string (ISO recommended)")
