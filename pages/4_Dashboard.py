from __future__ import annotations

import streamlit as st

from core.analytics import cash_in_out_budget, monthly_budget_summary, simple_break_even
from ui_shared import getRepos


st.set_page_config(page_title="Dashboard", layout="wide")

st.title("Dashboard")

repos = getRepos()

cash = cash_in_out_budget(repos).table
net = monthly_budget_summary(repos).table
be = simple_break_even(repos)

col1, col2, col3 = st.columns(3)
with col1:
    if not cash.empty:
        st.metric("Total cash in (2026)", f"{cash['cashIn'].sum():,.0f}")
with col2:
    if not cash.empty:
        st.metric("Total cash out (2026)", f"{cash['cashOut'].sum():,.0f}")
with col3:
    if be is not None:
        st.metric("Break-even sales (est.)", f"{be:,.0f}")

st.divider()

if not cash.empty:
    st.subheader("Cash in vs cash out")
    st.bar_chart(cash.set_index("month")[["cashIn", "cashOut"]])

if not net.empty:
    st.subheader("Net budget")
    st.line_chart(net.set_index("month")["netBudget"])
