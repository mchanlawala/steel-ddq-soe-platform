from io import BytesIO
from openpyxl import Workbook
import pandas as pd
from app.repository import InMemoryRepository
from app.services.excel_io import validate_workbook,load_operational_repository,evaluate_order_rows,build_output_workbook

def sample():
    wb=Workbook()
    ws=wb.active; ws.title="DDQ_Orders_Input"
    ws.append(["Customer_Name","Plant","Material_Code","Finished_Grade","Thickness_mm","Width_mm","Open_Qty_MT","Customer_Requested_Date","Required_Operations_To_Confirm"])
    ws.append(["DEMO","PUNE","CR-012","IS513-DD",1.2,1250,5,"2027-01-15","SLITTING"])
    ws=wb.create_sheet("Live_Inventory_Input")
    ws.append(["Inventory_ID","Plant","Material_Code","Grade","Thickness_mm","Width_mm","Available_Qty_MT","Available_Date","Status"])
    ws.append(["FG-1","PUNE","CR-012","IS513-DD",1.2,1250,8,"2027-01-01","AVAILABLE"])
    ws=wb.create_sheet("Live_WIP_Input")
    ws.append(["WIP_ID","Plant","Material_Code","Grade","Thickness_mm","Width_mm","Open_Qty_MT","Expected_Available_Date","Status","Remaining_Operations"])
    ws=wb.create_sheet("Capacity_Calendar_Input")
    ws.append(["Plant","Operation","Work_Date","Available_Capacity_MT"])
    ws.append(["PUNE","SLITTING","2027-01-02",10])
    out=BytesIO(); wb.save(out); return out.getvalue()

def test_validation_and_batch_evaluation():
    result=validate_workbook(sample(),"sample.xlsx")
    assert result.valid
    repo=InMemoryRepository(); load_operational_repository(result,repo)
    evaluations,errors=evaluate_order_rows(result,repo)
    assert errors.empty
    assert len(evaluations)==1
    assert evaluations.iloc[0]["Feasible_Qty_MT"]==5
    assert evaluations.iloc[0]["DDQ_Status"]=="FEASIBLE"

def test_historical_snapshot_is_not_used_as_atp():
    result=validate_workbook(sample(),"sample.xlsx")
    result.frames["inventory"]=pd.DataFrame()
    repo=InMemoryRepository(); load_operational_repository(result,repo)
    evaluations,_=evaluate_order_rows(result,repo)
    assert evaluations.iloc[0]["Feasible_Qty_MT"]==0

def test_missing_orders_sheet_is_error():
    wb=Workbook(); out=BytesIO(); wb.save(out)
    result=validate_workbook(out.getvalue(),"empty.xlsx")
    assert not result.valid
    assert any("Required worksheet is missing" in issue.message for issue in result.errors)

def test_output_workbook_generated():
    result=validate_workbook(sample(),"sample.xlsx")
    repo=InMemoryRepository(); load_operational_repository(result,repo)
    evaluations,errors=evaluate_order_rows(result,repo)
    output=build_output_workbook(result,evaluations,errors)
    assert output.startswith(b"PK")
