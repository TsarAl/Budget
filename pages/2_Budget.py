from __future__ import annotations

import pandas as pd
import streamlit as st

from core.analytics import cash_in_out_budget, monthly_budget_summary
from core.models import BudgetLine
from ui_shared import getRepos


st.set_page_config(page_title="Budget", layout="wide")

st.title("Budget")

repos = getRepos()

st.subheader("Budget lines (editable)")
lines = repos.listBudgetLines()

df = pd.DataFrame([l.model_dump() for l in lines])
if df.empty:
    st.info("No budget lines found. Import a workbook on the Home page.")
    st.stop()

edited = st.data_editor(
    df,
    width="stretch",
    num_rows="dynamic",
    column_config={"id": st.column_config.NumberColumn("id", disabled=True)},
    key="budget_editor",
)

if st.button("Save budget table", type="primary"):
    models: list[BudgetLine] = []
    for row in pd.DataFrame(edited).to_dict(orient="records"):
        try:
            models.append(BudgetLine.model_validate(row))
        except Exception:
            continue
    repos.replaceBudgetLines(models)
    st.success("Saved budget lines.")

st.divider()

st.subheader("Budget charts")

cash = cash_in_out_budget(repos).table
net = monthly_budget_summary(repos).table

if not cash.empty:
    st.write("Cash in / out by month")
    cash_plot = cash.set_index("month")[["cashIn", "cashOut"]]
    st.bar_chart(cash_plot)

if not net.empty:
    st.write("Net budget by month")
    st.line_chart(net.set_index("month")["netBudget"])
