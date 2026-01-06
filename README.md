# Enterprise Data Ingestion & Processing Platform (EDIP)

I built this to practice “enterprise-style” backend work: take messy raw data, validate it, process it in a pipeline, store it in SQL, and expose it via APIs.

This is not meant to be a full product — it’s a clean, testable backend project that shows how I think about ingestion + processing.

## What it does
- Ingest raw data from:
	- JSON (POST body)
	- CSV (file upload)
	- Remote API (fetch JSON from a URL)
- Validate records (basic schema/type checks)
- Transform records through a modular pipeline (`normalize` → `derive_fields`)
- Store raw + processed records in SQLite (via SQLAlchemy async)
- Query processed records via REST endpoints
- Add basic production touches: request IDs + consistent error handling

## Run locally
```powershell
cd enterprise-data-ingestion-platform
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn edip.api:app --reload
```

Open: http://127.0.0.1:8000/docs

## Quick demo
1) Ingest JSON
```powershell
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/ingest/json -ContentType application/json -Body '{"dataset":"prices","source":"manual","records":[{"symbol":"AAA","date":"2026-01-01","price":12.5},{"symbol":"AAA","date":"2026-01-02","price":13.1}]}'
```

2) Query
```powershell
Invoke-RestMethod http://127.0.0.1:8000/datasets
Invoke-RestMethod "http://127.0.0.1:8000/records?dataset=prices&symbol=AAA"
```

## Tests
```powershell
pytest -q
```

## Notes
- I kept the validation rules intentionally “light” so partial datasets still ingest.
- If you want stricter validation, extend `src/edip/validation.py`.
