# Excel-enabled DDQ / S&OE workflow

## UI and API routes
- Streamlit: `streamlit run app/ui.py` (http://localhost:8501)
- FastAPI: `uvicorn app.main:app --reload` (http://localhost:8000/docs)
- Download template: `GET /api/v1/templates/input`
- Validate workbook: `POST /api/v1/workbooks/validate` (multipart field: `file`)
- Process workbook: `POST /api/v1/workbooks/process` (multipart field: `file`, returns XLSX)

## Supported first-pass import
- DDQ order records
- Live finished-goods inventory
- Live WIP and remaining operations
- Dated plant / operation capacity calendar

Reservation and route reference sheets are retained in the output but not loaded as authoritative operational state. Inbound supply is also not inferred. These require confirmed source semantics and mapping.

## Data safety and ATP
Historical Book2 values are not ATP. Only uploaded live inventory, WIP and capacity rows are used by batch evaluation. Do not double count TOTAL-WIP with process-level WIP. Workbook processing is in memory for a request/session and not committed to this repository. Production exposure requires authentication, authorisation, secure storage policy, audit, file scanning and deployment hardening.
