from datetime import date, timedelta
from io import BytesIO
from openpyxl import Workbook
from fastapi import FastAPI, HTTPException, UploadFile, File, Form
from fastapi.responses import StreamingResponse, Response
from app.domain import QuoteEvaluation, QuoteRequest, Reservation
from app.repository import repository
from app.services.ddq import evaluate_quote
from app.services.excel_io import validate_workbook, load_operational_repository, evaluate_order_rows, build_output_workbook
import os
from datetime import datetime, timedelta, timezone
from uuid import UUID

app = FastAPI(title="Steel DDQ / S&OE Platform", version="0.2.0",
    description="Excel-enabled DDQ/S&OE workbench with quote evaluation and reservations.")
evaluations: dict[str, QuoteEvaluation] = {}

@app.get("/health")
def health():
    return {"status":"ok","service":"steel-ddq-soe-platform"}

@app.post("/api/v1/quotes/evaluate", response_model=QuoteEvaluation)
def evaluate(request: QuoteRequest):
    result=evaluate_quote(request,repository)
    evaluations[result.quote_id]=result
    return result

@app.post("/api/v1/quotes/{quote_id}/reserve", response_model=list[Reservation])
def reserve(quote_id:str):
    result=evaluations.get(quote_id)
    if result is None: raise HTTPException(status_code=404,detail="Quote evaluation not found.")
    if not result.reservation_eligible: raise HTTPException(status_code=409,detail="Full-quantity reservation is not eligible.")
    now=datetime.now(timezone.utc); ttl=int(os.getenv("QUOTE_TTL_MINUTES","30")); staged=[]
    for allocation in result.allocations:
        lot=next((x for x in repository.supply if x.id==allocation.supply_lot_id),None)
        if lot is None: raise HTTPException(status_code=409,detail="Supply lot no longer exists; re-evaluate quote.")
        reserved=repository.active_reserved(lot.id,now)
        if lot.quantity_mt-reserved<allocation.quantity_mt:
            raise HTTPException(status_code=409,detail="Supply changed; re-evaluate quote.")
        staged.append(Reservation(quote_id=quote_id,supply_lot_id=lot.id,
            quantity_mt=allocation.quantity_mt,expires_at=now+timedelta(minutes=ttl)))
    repository.reservations.extend(staged)
    return staged

@app.post("/api/v1/reservations/{reservation_id}/release")
def release(reservation_id:UUID):
    for reservation in repository.reservations:
        if reservation.id==reservation_id:
            reservation.released=True
            return {"reservation_id":str(reservation_id),"status":"RELEASED"}
    raise HTTPException(status_code=404,detail="Reservation not found.")

@app.get("/api/v1/templates/input")
def download_input_template():
    wb=Workbook()
    ws=wb.active; ws.title="DDQ_Orders_Input"
    ws.append(["Customer_Name","Plant","Material_Code","Finished_Grade","Thickness_mm","Width_mm","Length_mm","Open_Qty_MT","Customer_Requested_Date","Required_Operations_To_Confirm"])
    ws.append(["DEMO-CUSTOMER","PUNE","CR-012","IS513-DD",1.2,1250,None,5,date.today()+timedelta(days=10),"SLITTING"])
    ws=wb.create_sheet("Live_Inventory_Input")
    ws.append(["Inventory_ID","Plant","Material_Code","Grade","Thickness_mm","Width_mm","Available_Qty_MT","Available_Date","Status"])
    ws.append(["FG-DEMO-INPUT","PUNE","CR-012","IS513-DD",1.2,1250,8,date.today(),"AVAILABLE"])
    ws=wb.create_sheet("Live_WIP_Input")
    ws.append(["WIP_ID","Plant","Material_Code","Grade","Thickness_mm","Width_mm","Open_Qty_MT","Expected_Available_Date","Status","Remaining_Operations"])
    ws=wb.create_sheet("Capacity_Calendar_Input")
    ws.append(["Plant","Operation","Work_Date","Available_Capacity_MT"])
    ws.append(["PUNE","SLITTING",date.today()+timedelta(days=1),12])
    ws=wb.create_sheet("Reservation_Input")
    ws.append(["Quote_ID","Supply_Lot_ID","Reserved_Qty_MT","Expires_At","Released"])
    ws=wb.create_sheet("Material_Route_Rules")
    ws.append(["Plant","Material_Code","Grade","Required_Operations","Yield_pct","Valid_From","Valid_To"])
    ws=wb.create_sheet("Source_Book2_Data")
    ws.append(["Historical source data is optional and is not used for ATP."])
    output=BytesIO(); wb.save(output); output.seek(0)
    return StreamingResponse(output,media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition":'attachment; filename="Steel_DDQ_SOE_Input_Template.xlsx"'})


@app.post("/api/v1/workbooks/validate")
async def validate_workbook_upload(file: UploadFile = File(...)):
    payload=await file.read()
    result=validate_workbook(payload,file.filename or "upload.xlsx")
    return {"filename":result.filename,"valid":result.valid,
        "errors":[vars(x) for x in result.errors],"warnings":[vars(x) for x in result.warnings],
        "sheets":{key:len(frame) for key,frame in result.frames.items()}}

@app.post("/api/v1/workbooks/process")
async def process_workbook_upload(file: UploadFile = File(...)):
    payload=await file.read()
    result=validate_workbook(payload,file.filename or "upload.xlsx")
    if not result.valid:
        raise HTTPException(status_code=422,detail={"message":"Workbook validation failed","errors":[vars(x) for x in result.errors],"warnings":[vars(x) for x in result.warnings]})
    try:
        # A request-specific repository avoids modifying shared demo state across concurrent requests.
        from app.repository import InMemoryRepository
        batch_repository=InMemoryRepository()
        load_operational_repository(result,batch_repository)
        evaluations,row_errors=evaluate_order_rows(result,batch_repository)
        output=build_output_workbook(result,evaluations,row_errors)
    except Exception as exc:
        raise HTTPException(status_code=422,detail=f"Workbook processing failed: {exc}") from exc
    return Response(content=output,media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition":'attachment; filename="Steel_DDQ_SOE_Evaluation_Output.xlsx"'})
