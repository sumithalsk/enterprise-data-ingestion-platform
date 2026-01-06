import pytest

from edip.validation import ValidationError, validate_records


def test_validate_records_empty():
    with pytest.raises(ValidationError):
        validate_records([])


def test_validate_symbol_type():
    with pytest.raises(ValidationError):
           validate_records([{"symbol": 123}])
