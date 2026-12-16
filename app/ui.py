"""Streamlit UI for the Steel DDQ / S&OE workbook workflow."""
from __future__ import annotations
import hashlib
import pandas as pd
import streamlit as st

from app.repository import repository
from app.services.excel_io import (
    WorkbookResult, build_output_workbook, evaluate_order_rows,
    load_operational_repository, validate_workbook,
)

st.set_page_config(page_title="Steel DDQ / S&OE", page_icon="🏭", layout="wide")
st.title("🏭 Steel DDQ / S&OE Workbench")
st.caption("Upload Excel • Validate inputs • Evaluate ATP/pegging • Review exceptions • Export Excel")

with st.sidebar:
    st.header("Workbook")
    st.write("Upload the DDQ/S&OE input template (.xlsx).")
    st.warning("Historical Book2 fields are context only. ATP uses live inventory, live WIP and capacity inputs only.")
    uploaded=st.file_uploader("Input Excel workbook",type=["xlsx"],key="ddq_upload")

for key,default in (("ddq_workbook",None),("ddq_hash",None),("ddq_evaluations",None),("ddq_row_errors",None),("ddq_output",None)):
    if key not in st.session_state: st.session_state[key]=default

if uploaded:
    payload=uploaded.getvalue()
    digest=hashlib.sha256(payload).hexdigest()
    if digest!=st.session_state.ddq_hash:
        st.session_state.ddq_workbook=validate_workbook(payload,uploaded.name)
        st.session_state.ddq_hash=digest
        st.session_state.ddq_evaluations=None
        st.session_state.ddq_row_errors=None
        st.session_state.ddq_output=None

workbook:WorkbookResult|None=st.session_state.ddq_workbook
if workbook is None:
    st.info("Upload a workbook to inspect its sheets and generate DDQ evaluation outputs.")
    st.stop()

frames=workbook.frames
orders=frames.get("orders",pd.DataFrame())
inventory=frames.get("inventory",pd.DataFrame())
wip=frames.get("wip",pd.DataFrame())
capacity=frames.get("capacity",pd.DataFrame())

m1,m2,m3,m4=st.columns(4)
m1.metric("Orders",f"{len(orders):,}")
m2.metric("Live inventory lots",f"{len(inventory):,}")
m3.metric("WIP lots",f"{len(wip):,}")
m4.metric("Capacity buckets",f"{len(capacity):,}")

tabs=st.tabs(["Validation","Orders","Live Supply & WIP","Capacity Calendar","DDQ Evaluation","Excel Export"])
with tabs[0]:
    st.subheader("Workbook validation report")
    a,b,c=st.columns(3)
    a.metric("Errors",len(workbook.errors))
    b.metric("Warnings",len(workbook.warnings))
    c.metric("Status","READY" if workbook.valid else "BLOCKED")
    if workbook.issues:
        st.dataframe(pd.DataFrame([vars(x) for x in workbook.issues]),use_container_width=True,hide_index=True)
    else: st.success("No validation issues found.")
    st.caption(f"Uploaded file: {workbook.filename}")
with tabs[1]:
    st.subheader("DDQ order input")
    if orders.empty: st.warning("No order records found.")
    else:
        st.dataframe(orders,use_container_width=True,hide_index=True,height=520)
        st.download_button("Download order rows as CSV",orders.to_csv(index=False).encode(), "DDQ_Orders_Input.csv","text/csv")
with tabs[2]:
    left,right=st.columns(2)
    with left:
        st.markdown("#### Live finished-goods inventory")
        st.dataframe(inventory,use_container_width=True,hide_index=True,height=420)
    with right:
        st.markdown("#### Live WIP")
        st.dataframe(wip,use_container_width=True,hide_index=True,height=420)
    st.warning("Use one source row per physical lot. Do not add TOTAL-WIP and process-level WIP quantities unless their populations are proven disjoint.")
with tabs[3]:
    st.subheader("Capacity calendar by plant / operation / date")
    st.dataframe(capacity,use_container_width=True,hide_index=True,height=520)
with tabs[4]:
    st.subheader("Batch quote evaluation")
    st.write("Each order row is evaluated through the existing DDQ service. The run does not create reservations.")
    if not workbook.valid: st.error("Resolve workbook validation errors before running the evaluator.")
    elif st.button("Run DDQ evaluation",type="primary"):
        try:
            load_operational_repository(workbook,repository)
            evaluated,row_errors=evaluate_order_rows(workbook,repository)
            st.session_state.ddq_evaluations=evaluated
            st.session_state.ddq_row_errors=row_errors
            st.session_state.ddq_output=build_output_workbook(workbook,evaluated,row_errors)
        except Exception as exc:
            st.error(f"Evaluation failed: {exc}")
    evaluated=st.session_state.ddq_evaluations
    if evaluated is not None:
        if evaluated.empty: st.warning("No input rows could be evaluated.")
        else:
            status=evaluated["DDQ_Status"].value_counts().rename_axis("DDQ Status").reset_index(name="Order Lines")
            x1,x2,x3,x4=st.columns(4)
            x1.metric("Evaluated rows",len(evaluated))
            x2.metric("Feasible",int(evaluated["DDQ_Status"].eq("FEASIBLE").sum()))
            x3.metric("Partial / late",int(evaluated["DDQ_Status"].isin(["PARTIALLY_FEASIBLE","FEASIBLE_AFTER_REQUESTED_DATE"]).sum()))
            x4.metric("Not feasible",int(evaluated["DDQ_Status"].eq("NOT_FEASIBLE").sum()))
            st.bar_chart(status.set_index("DDQ Status")["Order Lines"])
            st.dataframe(evaluated,use_container_width=True,hide_index=True,height=520)
        row_errors=st.session_state.ddq_row_errors
        if row_errors is not None and not row_errors.empty:
            st.error("Some order rows could not be converted into quote requests.")
            st.dataframe(row_errors,use_container_width=True,hide_index=True)
with tabs[5]:
    st.subheader("Export complete Excel output")
    if st.session_state.ddq_output is None:
        st.info("Run DDQ evaluation first. The output will contain summary, DDQ evaluations, row errors, validation report and imported source sheets.")
    else:
        st.success("Your processed workbook is ready.")
        st.download_button("⬇ Download Steel DDQ / S&OE Evaluation Output.xlsx",
            data=st.session_state.ddq_output,
            file_name="Steel_DDQ_SOE_Evaluation_Output.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            type="primary")
