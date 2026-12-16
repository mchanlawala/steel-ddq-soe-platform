"""Workbook validation, import and report export for the DDQ/S&OE workbench."""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import date
from io import BytesIO
from typing import Any
import math
import re
import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

SHEETS = {
 "orders":"DDQ_Orders_Input", "inventory":"Live_Inventory_Input",
 "wip":"Live_WIP_Input", "capacity":"Capacity_Calendar_Input",
 "reservations":"Reservation_Input", "routes":"Material_Route_Rules",
 "source":"Source_Book2_Data",
}
MAX_UPLOAD_BYTES = 25 * 1024 * 1024
MAX_ROWS_PER_SHEET = 250_000
ALIASES = {
 "orders":{"customer":["Customer_Name","B P Name","Customer"],"plant":["Plant"],
 "material":["Material_Code","SO MATERIAL","Material"],"grade":["Finished_Grade","GRADE","Grade"],
 "thickness":["Thickness_mm","THICKNESS","Thickness"],"width":["Width_mm","WIDTH","Width"],
 "length":["Length_mm","LENGTH","Length"],"quantity":["Open_Qty_MT","Open Qty","Order_Qty_MT","Order Qty."],
 "requested_date":["Customer_Requested_Date","Customer Req date","Requested_Date"],
 "operations":["Required_Operations_To_Confirm","Operations"]},
 "inventory":{"id":["Inventory_ID","Lot_ID","Coil_ID","Supply_Lot_ID"],"plant":["Plant"],
 "material":["Material_Code","Material"],"grade":["Grade","Finished_Grade"],"thickness":["Thickness_mm","Thickness"],
 "width":["Width_mm","Width"],"length":["Length_mm","Length"],"quantity":["Available_Qty_MT","Quantity_MT","Quantity"],
 "date":["Available_Date","Availability_Date"],"status":["Status","Supply_Status"]},
 "wip":{"id":["WIP_ID","Lot_ID","Coil_ID"],"plant":["Plant"],"material":["Material_Code","Material"],
 "grade":["Grade","Finished_Grade"],"thickness":["Thickness_mm","Thickness"],"width":["Width_mm","Width"],
 "length":["Length_mm","Length"],"quantity":["Open_Qty_MT","Quantity_MT","Quantity"],
 "date":["Expected_Available_Date","Available_Date","ETA"],"status":["Status"],
 "operations":["Remaining_Operations","Remaining_Operation"]},
 "capacity":{"plant":["Plant"],"operation":["Operation","Work_Centre","Workcenter"],
 "date":["Work_Date","Date"],"capacity":["Available_Capacity_MT","Available_MT","Available_Qty_MT"]},
}

@dataclass
class ValidationIssue:
 severity:str
 sheet:str
 row:int|None
 field:str
 message:str

@dataclass
class WorkbookResult:
 frames:dict[str,pd.DataFrame]=field(default_factory=dict)
 issues:list[ValidationIssue]=field(default_factory=list)
 filename:str=""
 @property
 def errors(self): return [x for x in self.issues if x.severity=="ERROR"]
 @property
 def warnings(self): return [x for x in self.issues if x.severity=="WARNING"]
 @property
 def valid(self): return not self.errors

def _clean(df):
 df=df.copy()
 df.columns=[str(c).strip() if c is not None else "" for c in df.columns]
 return df.loc[:,[c for c in df.columns if c and not c.lower().startswith("unnamed:")]]

def _column(df,aliases):
 lookup={str(c).strip().lower():c for c in df.columns}
 return next((lookup[a.lower()] for a in aliases if a.lower() in lookup),None)

def _resolve(df,category):
 return {k:_column(df,v) for k,v in ALIASES[category].items()}

def _val(row,mapping,key,default=None):
 col=mapping.get(key)
 if not col: return default
 value=row.get(col,default)
 return default if pd.isna(value) else value

def _number(value,required=False):
 if value is None or (isinstance(value,str) and not value.strip()):
  if required: raise ValueError("Value is required.")
  return None
 n=float(value)
 if not math.isfinite(n): raise ValueError("Value must be finite.")
 return n

def _date(value,required=False):
 if value is None or (isinstance(value,str) and not value.strip()):
  if required: raise ValueError("Date is required.")
  return None
 d=pd.to_datetime(value,errors="coerce")
 if pd.isna(d): raise ValueError("Invalid date.")
 return d.date()

def _ops(value):
 if value is None or (isinstance(value,float) and pd.isna(value)): return []
 return [x.strip().upper() for x in re.split(r"[,;|>]",str(value)) if x.strip()]

def validate_workbook(payload:bytes,filename="upload.xlsx"):
 result=WorkbookResult(filename=filename)
 if not payload: result.issues.append(ValidationIssue("ERROR","",None,"","Uploaded file is empty.")); return result
 if len(payload)>MAX_UPLOAD_BYTES: result.issues.append(ValidationIssue("ERROR","",None,"", "File exceeds 25 MB limit.")); return result
 if not filename.lower().endswith(".xlsx"): result.issues.append(ValidationIssue("ERROR","",None,"","Only .xlsx files are supported.")); return result
 try: book=pd.read_excel(BytesIO(payload),sheet_name=None,engine="openpyxl")
 except Exception as exc: result.issues.append(ValidationIssue("ERROR","",None,"",f"Workbook could not be opened: {exc}")); return result
 for key,sheet in SHEETS.items():
  if sheet not in book:
   severity="ERROR" if key=="orders" else "WARNING"
   msg="Required worksheet is missing." if key=="orders" else "Worksheet missing; category not imported."
   result.issues.append(ValidationIssue(severity,sheet,None,"",msg))
   result.frames[key]=pd.DataFrame()
  else:
   frame=_clean(book[sheet])
   if len(frame)>MAX_ROWS_PER_SHEET:
    result.issues.append(ValidationIssue("ERROR",sheet,None,"","Row limit exceeded (250,000)."))
    frame=pd.DataFrame()
   result.frames[key]=frame.dropna(how="all")
 for category in ("orders","inventory","wip","capacity"):
  df=result.frames[category]
  if df.empty: continue
  mapping=_resolve(df,category)
  required={
   "orders":["plant","material","grade","thickness","width","quantity","requested_date"],
   "inventory":["id","plant","material","grade","thickness","width","quantity","date"],
   "wip":["id","plant","material","grade","thickness","width","quantity","date"],
   "capacity":["plant","operation","date","capacity"]
  }[category]
  for field in required:
   if not mapping.get(field):
    result.issues.append(ValidationIssue("ERROR",SHEETS[category],None,field,
     "Required column not found. Accepted: "+", ".join(ALIASES[category][field])+"."))
  if category in ("inventory","wip") and not mapping.get("status"):
   result.issues.append(ValidationIssue("WARNING",SHEETS[category],None,"status","Missing status; rows default to AVAILABLE."))
  if category=="wip" and not mapping.get("operations"):
   result.issues.append(ValidationIssue("WARNING",SHEETS[category],None,"operations","Remaining operations missing; routed WIP will not match."))
  if category=="orders" and not mapping.get("customer"):
   result.issues.append(ValidationIssue("WARNING",SHEETS[category],None,"customer","Customer not found; generic label used."))
  if any(not mapping.get(x) for x in required): continue
  for idx,row in df.iterrows():
   excel_row=int(idx)+2
   for field in required:
    value=row.get(mapping[field])
    if pd.isna(value) or (isinstance(value,str) and not value.strip()):
     result.issues.append(ValidationIssue("ERROR",SHEETS[category],excel_row,field,"Required value is blank."))
   for field in ("thickness","width","quantity","capacity"):
    col=mapping.get(field)
    if col and not pd.isna(row.get(col)):
     try:
      n=_number(row.get(col))
      if field in ("thickness","width") and n is not None and n<=0: raise ValueError("Must be greater than zero.")
      if field in ("quantity","capacity") and n is not None and n<0: raise ValueError("Must be zero or greater.")
     except Exception as exc: result.issues.append(ValidationIssue("ERROR",SHEETS[category],excel_row,field,str(exc)))
   for field in ("requested_date","date"):
    col=mapping.get(field)
    if col and not pd.isna(row.get(col)):
     try: _date(row.get(col))
     except Exception as exc: result.issues.append(ValidationIssue("ERROR",SHEETS[category],excel_row,field,str(exc)))
 orders=result.frames["orders"]
 for col in ("FG_Stock_Snapshot_MT","Total_WIP_Snapshot_MT","Historical_Dispatch_MT"):
  if col in orders.columns:
   result.issues.append(ValidationIssue("WARNING",SHEETS["orders"],None,col,"Historical snapshot only; excluded from ATP calculations."))
 if result.frames["inventory"].empty and result.frames["wip"].empty:
  result.issues.append(ValidationIssue("WARNING","",None,"","No live inventory or WIP rows. Historical fields cannot be used as ATP."))
 return result

def load_operational_repository(workbook,repository):
 from app.domain import CapacityBucket,SupplyLot,SupplyStatus,SupplyType
 supply=[]
 for category,stype in (("inventory",SupplyType.FINISHED_GOODS),("wip",SupplyType.WIP)):
  df=workbook.frames.get(category,pd.DataFrame())
  if df.empty: continue
  m=_resolve(df,category)
  for _,row in df.iterrows():
   status_text=str(_val(row,m,"status","AVAILABLE")).strip().upper()
   status=SupplyStatus(status_text) if status_text in SupplyStatus.__members__ else SupplyStatus.AVAILABLE
   item=SupplyLot(id=str(_val(row,m,"id")),plant=str(_val(row,m,"plant")).strip().upper(),
    material=str(_val(row,m,"material")).strip(),grade=str(_val(row,m,"grade")).strip(),
    thickness_mm=_number(_val(row,m,"thickness"),True),width_mm=_number(_val(row,m,"width"),True),
    length_mm=_number(_val(row,m,"length")),quantity_mt=_number(_val(row,m,"quantity"),True),
    available_date=_date(_val(row,m,"date"),True),supply_type=stype,status=status,
    remaining_operations=_ops(_val(row,m,"operations")))
   supply.append(item)
 capacity=[]
 df=workbook.frames.get("capacity",pd.DataFrame())
 if not df.empty:
  m=_resolve(df,"capacity")
  for _,row in df.iterrows():
   capacity.append(CapacityBucket(plant=str(_val(row,m,"plant")).strip().upper(),
    operation=str(_val(row,m,"operation")).strip().upper(),work_date=_date(_val(row,m,"date"),True),
    available_mt=_number(_val(row,m,"capacity"),True)))
 repository.supply=supply
 repository.capacity=capacity
 repository.reservations=[]

def evaluate_order_rows(workbook,repository):
 from app.domain import QuoteRequest
 from app.services.ddq import evaluate_quote
 df=workbook.frames.get("orders",pd.DataFrame())
 m=_resolve(df,"orders") if not df.empty else {}
 evaluated=[]; errors=[]
 for idx,row in df.iterrows():
  excel_row=int(idx)+2
  try:
   req=QuoteRequest(customer=str(_val(row,m,"customer","UNSPECIFIED-CUSTOMER")),
    plant=str(_val(row,m,"plant")).strip().upper(),material=str(_val(row,m,"material")).strip(),
    grade=str(_val(row,m,"grade")).strip(),thickness_mm=_number(_val(row,m,"thickness"),True),
    width_mm=_number(_val(row,m,"width"),True),length_mm=_number(_val(row,m,"length")),
    quantity_mt=_number(_val(row,m,"quantity"),True),requested_date=_date(_val(row,m,"requested_date"),True),
    operations=_ops(_val(row,m,"operations")))
   quote=evaluate_quote(req,repository)
   evaluated.append({"Source_Row":excel_row,"Customer":req.customer,"Plant":req.plant,"Material":req.material,
    "Grade":req.grade,"Thickness_mm":req.thickness_mm,"Width_mm":req.width_mm,
    "Requested_Qty_MT":quote.requested_quantity_mt,"Feasible_Qty_MT":quote.feasible_quantity_mt,
    "Shortage_MT":quote.shortage_mt,"Requested_Date":quote.requested_date,
    "Proposed_Promise_Date":quote.proposed_promise_date,"DDQ_Status":quote.status,
    "Reservation_Eligible":quote.reservation_eligible,"Quote_ID":quote.quote_id,
    "Allocations":"; ".join(f"{a.supply_lot_id}: {a.quantity_mt:.3f} MT ({a.available_date})" for a in quote.allocations),
    "Constraints":" | ".join(quote.constraints)})
  except Exception as exc: errors.append({"Source_Row":excel_row,"Error":str(exc)})
 return pd.DataFrame(evaluated),pd.DataFrame(errors)

def build_output_workbook(workbook,evaluations,row_errors):
 out=BytesIO()
 summary=pd.DataFrame([
  ["Source workbook",workbook.filename],["Order rows",len(workbook.frames.get("orders",[]))],
  ["Evaluated rows",len(evaluations)],["Evaluation errors",len(row_errors)],
  ["Validation errors",len(workbook.errors)],["Validation warnings",len(workbook.warnings)],
  ["ATP basis","Live Inventory + Live WIP + Capacity only; historical snapshot excluded"],
  ["Reservations","No reservations are created by batch evaluation"]],
  columns=["Metric","Value"])
 validation=pd.DataFrame([vars(x) for x in workbook.issues])
 with pd.ExcelWriter(out,engine="openpyxl",datetime_format="dd-mmm-yyyy") as writer:
  summary.to_excel(writer,sheet_name="Run_Summary",index=False)
  evaluations.to_excel(writer,sheet_name="DDQ_Evaluations",index=False)
  row_errors.to_excel(writer,sheet_name="Evaluation_Errors",index=False)
  validation.to_excel(writer,sheet_name="Validation_Report",index=False)
  for key,frame in workbook.frames.items():
   frame.to_excel(writer,sheet_name=("Input_"+SHEETS[key])[:31],index=False)
  for ws in writer.book.worksheets:
   ws.freeze_panes="A2"; ws.auto_filter.ref=ws.dimensions
   for cell in ws[1]:
    cell.font=Font(bold=True,color="FFFFFF"); cell.fill=PatternFill("solid",fgColor="17365D")
    cell.alignment=Alignment(wrap_text=True,vertical="center")
   ws.row_dimensions[1].height=30
   for cells in ws.columns:
    width=min(max((len(str(c.value)) if c.value is not None else 0 for c in cells[:250]),default=10)+2,48)
    ws.column_dimensions[get_column_letter(cells[0].column)].width=max(12,width)
 return out.getvalue()
