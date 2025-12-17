from __future__ import annotations

import pandas as pd
import streamlit as st

from core.analytics import simple_break_even
from core.models import Assumption, BreakEvenLine
from ui_shared import getRepos


st.set_page_config(page_title="Break-even", layout="wide")

st.title("Break-even")

repos = getRepos()

st.subheader("Break-even estimate")
be = simple_break_even(repos)
if be is None:
    st.info("Break-even estimate not available yet.")
else:
    st.metric("Estimated annual break-even sales", f"{be:,.0f}")

st.divider()

st.subheader("Assumptions")
assumptions = repos.listAssumptions()
ass_df = pd.DataFrame([a.model_dump() for a in assumptions])
if ass_df.empty:
    ass_df = pd.DataFrame(columns=["key", "value"])

ass_edited = st.data_editor(ass_df, width="stretch", num_rows="dynamic", key="assumptions_editor")
if st.button("Save assumptions", type="primary"):
    for row in pd.DataFrame(ass_edited).to_dict(orient="records"):
        try:
            a = Assumption.model_validate(row)
        except Exception:
            continue
        repos.setAssumption(a.key, a.value)
    st.success("Saved assumptions.")

st.divider()

st.subheader("Salesperson break-even table")
lines = repos.listBreakEven()
be_df = pd.DataFrame([l.model_dump() for l in lines])
if be_df.empty:
    st.info("No break-even table found. Import a workbook on the Home page.")
    st.stop()

be_edited = st.data_editor(
    be_df,
    width="stretch",
    num_rows="dynamic",
    column_config={"id": st.column_config.NumberColumn("id", disabled=True)},
    key="breakeven_editor",
)

if st.button("Save break-even table", type="primary"):
    models: list[BreakEvenLine] = []
    for row in pd.DataFrame(be_edited).to_dict(orient="records"):
        try:
            models.append(BreakEvenLine.model_validate(row))
        except Exception:
            continue
    repos.replaceBreakEven(models)
    st.success("Saved break-even rows.")

st.divider()

st.subheader("Charts")
plot = pd.DataFrame(be_edited)
if "salesperson" in plot.columns and "baseSales" in plot.columns:
    plot["baseSales"] = pd.to_numeric(plot["baseSales"], errors="coerce")
    plot = plot.dropna(subset=["baseSales"])
    if not plot.empty:
        st.bar_chart(plot.set_index("salesperson")["baseSales"])
