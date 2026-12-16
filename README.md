# Steel DDQ / S&OE Platform

A development starter for steel service-centre Due-Date Quoting (DDQ) and Sales & Operations Execution (S&OE).

## What it does
- Evaluates customer order requests against specification-matched supply.
- Excludes QA-held/blocked stock and deducts active reservations.
- Checks requested operation capacity against dated capacity buckets.
- Returns feasible quantity, shortage, proposed promise date and constraint explanations.
- Keeps quote evaluation separate from explicit reservation.

> This repository uses synthetic demonstration data only. Do not commit the original `Book2.xlsx`, customer names, contracts, or real order data. Book2 is a historical snapshot; it does not provide live inventory, reservation, operation-level WIP ETA, QA release, finite capacity or logistics data needed for production ATP.

## Run locally
Python 3.11+:

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

API docs: http://127.0.0.1:8000/docs

Run tests: `pytest -q`

## Endpoints
- `GET /health`
- `POST /api/v1/quotes/evaluate`
- `POST /api/v1/quotes/{quote_id}/reserve`
- `POST /api/v1/reservations/{reservation_id}/release`

Example request:
```json
{
  "customer": "DEMO-CUSTOMER",
  "plant": "PUNE",
  "material": "CR-012",
  "grade": "IS513-DD",
  "thickness_mm": 1.2,
  "width_mm": 1250,
  "quantity_mt": 12,
  "requested_date": "2026-12-30",
  "operations": ["SLITTING"]
}
```

All fixture supply/capacity values are synthetic and illustrative, not customer commitments.

## Architecture
Sales UI -> FastAPI -> DDQ service -> specification rules + ATP pegging + capacity check -> promise proposal -> reservation ledger -> S&OE exceptions.

The MVP uses in-memory repositories. Production requires PostgreSQL transactions, concurrency control, audit trail, authentication, validated ERP/MES/WMS integrations and a finite-capacity scheduler.

## Book2 integration guidance
Use Book2 privately for historical order/backlog profiling and source-field mapping. Validate duplicate order lines, units, stock semantics and process WIP definitions. Do not add `TOTAL-WIP` to individual process-WIP columns unless they are proven disjoint. Do not treat the historical snapshot as live ATP.

## Roadmap
1. PostgreSQL persistence and atomic multi-line reservations.
2. ERP/MES/WMS adapters and source freshness.
3. Multi-operation finite-capacity scheduling, setups, yields and shift calendars.
4. Split quantity/date proposals, alternate plant/material scenarios and logistics.
5. S&OE workbench, exception prioritisation, audit and deployment.
