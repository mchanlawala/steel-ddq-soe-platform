# Steel DDQ / S&OE Platform

Excel-driven Due-Date Quoting (DDQ), available-to-promise (ATP) evaluation and Sales & Operations Execution workbench for steel service centres.

## Features
- Streamlit browser UI for Excel upload, validation, sheet previews and report download.
- FastAPI endpoints remain available for quote evaluation and explicit reservations.
- Batch DDQ evaluation reuses the domain model and existing DDQ service.
- Displays feasible quantity, shortage, proposed promise date, supply allocations and constraint explanations.
- Exports a multi-sheet Excel workbook with run summary, quote evaluations, evaluation errors, validation report and imported workbook sheets.
- Keeps historical order snapshots separate from current supply and capacity inputs.

> The workbook is evaluated in process memory and is not persisted to disk by the UI. Do not upload sensitive customer/order information to a publicly exposed instance without adding authentication, access controls, encryption, retention policy and secure deployment.

## Run the UI and API

Python 3.11+:

```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt

# Terminal 1: API
uvicorn app.main:app --reload

# Terminal 2: UI
streamlit run app/ui.py
```

UI: http://localhost:8501

API docs: http://127.0.0.1:8000/docs

Run tests:

```bash
pytest -q
```

## Workbook structure

The UI recognises the sheets from `Steel_DDQ_SOE_Input.xlsx`:

| Sheet | Purpose |
|---|---|
| `DDQ_Orders_Input` | Customer demand / due-date requests |
| `Live_Inventory_Input` | Current finished-goods lots and availability |
| `Live_WIP_Input` | WIP lots, expected availability and remaining operations |
| `Capacity_Calendar_Input` | Plant / operation / date capacity buckets |
| `Reservation_Input` | Reservation data input (reviewed but not yet imported into the MVP reservation ledger) |
| `Material_Route_Rules` | Route master reference (not yet used as an automated route resolver) |
| `Source_Book2_Data` | Original historical fields retained for traceability; not used as live ATP |

Operational sheet aliases are handled in the Excel import service. Required fields are validated before batch evaluation. Input files are limited to 25 MB and 250,000 data rows per worksheet.

## Important ATP and data governance rules

- Book2 is a historical snapshot. FG stock, TOTAL-WIP and dispatch fields from the historical source are not live ATP.
- ATP is evaluated from the uploaded `Live_Inventory_Input`, `Live_WIP_Input` and `Capacity_Calendar_Input` sheets only.
- No supply is inferred from historical snapshot values.
- Do not add TOTAL-WIP to individual process-WIP quantities unless those populations are proven disjoint.
- Supply lots must be represented once. Avoid duplicate physical coils in multiple supply sheets.
- Batch evaluation does not create reservations. Reservation remains an explicit API action.
- The current DDQ logic is a date-bucket MVP, not a full finite-capacity optimiser. It does not yet model sequence-dependent setup, operation precedence over multiple calendars, yield loss, split-date schedules, transport, alternate material equivalence or production-grade multi-user concurrency.
- The MVP importer supports finished goods and WIP supply. Inbound supply, imported reservation rows and route-rule-driven operation derivation require a separately validated source contract before they can safely participate in ATP.

## API endpoints
- `GET /health`
- `POST /api/v1/quotes/evaluate`
- `POST /api/v1/quotes/{quote_id}/reserve`
- `POST /api/v1/reservations/{reservation_id}/release`

## Security
This public repository must contain only synthetic demonstration data. Never commit customer names, contracts, original Book2 exports or operational Excel input files. The UI currently processes an uploaded workbook in memory for the active Streamlit session; production deployment requires authentication, authorisation, audit logs, secure temporary storage and data-retention controls.

## Architecture
Browser UI (Streamlit) -> Excel validation/import/export service -> existing DDQ domain service -> in-memory supply/capacity repository. FastAPI continues to expose quote evaluation and explicit reservation APIs.

Production requires PostgreSQL transactions, concurrency control, audited reservations, authenticated ERP/MES/WMS integrations, source freshness checks and a finite-capacity scheduling engine.
