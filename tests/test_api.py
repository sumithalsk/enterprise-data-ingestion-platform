import pytest
from fastapi.testclient import TestClient

from edip.api import app


@pytest.fixture()
def client():
    with TestClient(app) as client:
        yield client


def test_ingest_json_and_query(client):
    payload = {
        "dataset": "prices",
        "source": "unit-test",
        "records": [
            {"symbol": "aaa", "date": "2026-01-01", "price": "12.50"},
            {"symbol": "AAA", "date": "2026-01-02", "price": 13.1},
        ],
    }

    r = client.post("/ingest/json", json=payload)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["dataset"] == "prices"
    assert body["record_count"] == 2

    r2 = client.get("/records", params={"dataset": "prices", "symbol": "AAA"})
    assert r2.status_code == 200, r2.text
    rows = r2.json()
    assert len(rows) >= 2
    assert all(row["symbol"] == "AAA" for row in rows)
