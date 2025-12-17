from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st

from core.analytics import employee_daily_view, employee_monthly_actuals_view, employee_monthly_view, employee_weekly_view
from core.employee_facts_source import CsvEmployeeFactsSource
from core.models import Employee
from ui_shared import getAppConfig, getRepos, setConfigBool


st.set_page_config(page_title="Employees", layout="wide")

st.title("Employees")

repos = getRepos()
cfg = getAppConfig()

today = date.today()

employees = repos.listEmployees()

st.subheader("Employee detail")

if not employees:
    st.info("No employees found. Import a workbook on the Home page.")
    st.stop()


def _fmt_money(x) -> str:
    try:
        v = float(x)
    except Exception:
        return ""
    if v < 0:
        return f"({abs(v):,.2f})"
    return f"{v:,.2f}"


def _fmt_pct(x) -> str:
    try:
        v = float(x)
    except Exception:
        return ""
    if v < 0:
        return f"({abs(v):.2f}%)"
    return f"{v:.2f}%"


def _date_range_days(start: date, end: date) -> list[date]:
    if end < start:
        return []
    n = (end - start).days
    return [start + timedelta(days=i) for i in range(n + 1)]


def _week_starts(start: date, end: date) -> list[date]:
    if end < start:
        return []
    first = start - timedelta(days=start.weekday())
    out: list[date] = []
    cur = first
    while cur <= end:
        out.append(cur)
        cur = cur + timedelta(days=7)
    return out


def _style_metric_table(df: pd.DataFrame, corner_label: str) -> pd.io.formats.style.Styler:
    # Put selected year in the top-left cell (index header).
    if df.index.name is None or str(df.index.name).strip() == "":
        df = df.copy()
        df.index.name = corner_label
    money_rows = [idx for idx in df.index if " $" in str(idx) or str(idx).endswith("$")]
    pct_rows = [idx for idx in df.index if "%" in str(idx)]
    styled = df.style
    if money_rows:
        styled = styled.format(_fmt_money, subset=pd.IndexSlice[money_rows, :])
    if pct_rows:
        styled = styled.format(_fmt_pct, subset=pd.IndexSlice[pct_rows, :])
    return styled


def _month_labels(start: date, end: date) -> list[str]:
    if end < start:
        return []
    cur = date(start.year, start.month, 1)
    last = date(end.year, end.month, 1)
    out: list[str] = []
    while cur <= last:
        out.append(cur.strftime("%b-%Y"))
        if cur.month == 12:
            cur = date(cur.year + 1, 1, 1)
        else:
            cur = date(cur.year, cur.month + 1, 1)
    return out


def _ensure_data_dir(root: Path) -> Path:
    p = root / "data"
    p.mkdir(parents=True, exist_ok=True)
    return p

name_to_employee: dict[str, Employee] = {}
for e in employees:
    name = (e.employeeName or "").strip()
    if not name:
        continue
    # Deduplicate dropdown by name; prefer the lowest id if present.
    if name not in name_to_employee:
        name_to_employee[name] = e
    else:
        cur = name_to_employee[name]
        if cur.id is None and e.id is not None:
            name_to_employee[name] = e
        elif cur.id is not None and e.id is not None and e.id < cur.id:
            name_to_employee[name] = e

employee_names = sorted(name_to_employee.keys(), key=lambda s: s.casefold())

selected_name = st.selectbox("Select employee", options=employee_names)

selected = name_to_employee.get(selected_name)

if selected is not None:
    spacer, year_label_col, year_input_col = st.columns([7, 1, 2])
    with spacer:
        st.write("")
    with year_label_col:
        st.write("Year")
    with year_input_col:
        selected_year = int(
            st.number_input(
                "Year",
                min_value=int(cfg.yearMin),
                max_value=int(cfg.yearMax),
                value=today.year,
                step=1,
                label_visibility="collapsed",
                key="employees_year",
            )
        )

    year_label = str(selected_year)

    # Date range is driven by the selected year.
    # - Current year: end at yesterday (today - offset)
    # - Other years: show full year (for display and entry)
    if selected_year == today.year:
        end_date = today - timedelta(days=max(0, cfg.endOffsetDays))
    else:
        end_date = date(selected_year, 12, 31)

    start_date = date(selected_year, 1, 1)
    if cfg.startDate and cfg.startDate.year == selected_year and cfg.startDate > start_date:
        start_date = cfg.startDate

    # Caption removed per UX request.

    # Optional auto-import from configured CSV files
    if cfg.autoImportIfExists and not st.session_state.get("employees_auto_import_done"):
        src = CsvEmployeeFactsSource()
        try:
            src.importFiles(repos, cfg.dailyCsvPath, cfg.weeklyCsvPath)
        except Exception:
            pass
        st.session_state["employees_auto_import_done"] = True

    tab_monthly, tab_weekly, tab_daily, tab_import = st.tabs(["Monthly", "Weekly", "Daily", "Import"])

    with tab_monthly:
        st.caption("Transposed view (metrics as rows, time as columns).")
        actuals = employee_monthly_actuals_view(repos, selected, start_date, end_date)
        options = ["Show summary only", "Show grid even if empty"]
        default_idx = 1 if cfg.monthlyShowEmptyGrid else 0
        show_empty = st.radio(
            "Monthly display",
            options=options,
            index=default_idx,
            horizontal=True,
            key=f"monthly_display_{selected.id or selected.employeeName}",
        )

        # Persist choice into config.ini
        want_empty_grid = show_empty == "Show grid even if empty"
        if want_empty_grid != cfg.monthlyShowEmptyGrid:
            setConfigBool("employees", "monthlyShowEmptyGrid", want_empty_grid)
            cfg = getAppConfig()

        if actuals is None or actuals.empty:
            st.info("No daily sales/COGS and/or weekly wages found yet for this employee.")
            if show_empty == "Show grid even if empty":
                cols = _month_labels(start_date, end_date)
                empty = pd.DataFrame(
                    index=[
                        "Sales $",
                        "COGS $",
                        "COGS%",
                        "Gross Profit $",
                        "Wage $",
                        "Commission $",
                        "Net After Wage $",
                        "GP%",
                        "Comm%",
                        "Net Margin %",
                    ],
                    columns=cols,
                )
                st.dataframe(_style_metric_table(empty, year_label), width="stretch", height=320)
        else:
            st.write("Monthly (derived from daily sales/COGS and weekly wages)")
            st.dataframe(_style_metric_table(actuals, year_label), width="stretch", height=320)

    with tab_weekly:
        if selected.id is None:
            st.info("Select an employee with a saved id to enter weekly wages.")
        else:
            st.subheader("Weekly entry (wages)")
            weeks = _week_starts(start_date, end_date)
            existing = repos.listEmployeeWeeklyWages(selected.id, start_date, end_date)
            by_week = {r.week_start: r for r in existing}
            wage_rows: list[dict[str, object]] = []
            for w in weeks:
                r = by_week.get(w)
                wage_rows.append(
                    {
                        "employee_id": selected.id,
                        "week_start": w.isoformat(),
                        "wage": float(r.wage) if r and r.wage is not None else None,
                    }
                )
            wage_df = pd.DataFrame(wage_rows)
            # Show current year in the top-left grid cell by using the index header.
            wage_df.index = [""] * len(wage_df)
            wage_df.index.name = year_label

            edited_wage = st.data_editor(
                wage_df,
                width="stretch",
                height=420,
                hide_index=False,
                num_rows="fixed",
                column_config={
                    "employee_id": st.column_config.NumberColumn("employee_id", disabled=True),
                    "week_start": st.column_config.TextColumn("week_start", disabled=True),
                    "wage": st.column_config.NumberColumn("wage", format="%'.2f", step=0.01),
                },
                key=f"weekly_wage_editor_{selected.id}",
            )
            c1, c2 = st.columns([1, 2])
            with c1:
                if st.button("Save weekly wages", type="primary", width="stretch"):
                    rows = []
                    for r in pd.DataFrame(edited_wage).to_dict(orient="records"):
                        if r.get("wage") is None or (isinstance(r.get("wage"), float) and pd.isna(r.get("wage"))):
                            continue
                        rows.append(
                            {
                                "employee_id": int(r["employee_id"]),
                                "week_start": str(r["week_start"]),
                                "wage": r.get("wage"),
                            }
                        )
                    if rows:
                        from core.employee_facts_source import upsertWeeklyWages

                        upsertWeeklyWages(repos, rows)
                        st.success(f"Saved {len(rows)} weekly wage rows.")
                    else:
                        st.info("No wage values entered.")
            with c2:
                # Build a full-extent weekly summary (weeks up to end_date), even when some weeks have no data.
                wdf = pd.DataFrame(edited_wage)
                if not wdf.empty:
                    wdf["week_start"] = wdf["week_start"].astype(str)
                    wdf["wage"] = pd.to_numeric(wdf["wage"], errors="coerce").fillna(0.0)
                else:
                    wdf = pd.DataFrame({"week_start": [w.isoformat() for w in weeks], "wage": [0.0] * len(weeks)})

                # Aggregate daily sales/cogs from DB into week buckets.
                drows = repos.listEmployeeDaily(selected.id, start_date, end_date)
                ddf = pd.DataFrame(
                    {
                        "day": [r.day for r in drows],
                        "sales": [float(r.sales) if r.sales is not None else 0.0 for r in drows],
                        "cogs": [float(r.cogs) if r.cogs is not None else 0.0 for r in drows],
                    }
                )
                if ddf.empty:
                    ddf = pd.DataFrame(columns=["week_start", "sales", "cogs"])
                else:
                    ddf["week_start"] = ddf["day"].apply(lambda d: (d - timedelta(days=d.weekday())).isoformat())
                    ddf = ddf.groupby("week_start", as_index=False).sum(numeric_only=True)

                dfm = pd.merge(ddf, wdf[["week_start", "wage"]], on="week_start", how="outer")
                # Avoid pandas downcasting warnings by filling numeric columns explicitly.
                for c in ["sales", "cogs", "wage"]:
                    if c in dfm.columns:
                        dfm[c] = pd.to_numeric(dfm[c], errors="coerce").fillna(0.0)
                dfm = dfm.sort_values("week_start").reset_index(drop=True)
                if dfm.empty:
                    st.info("No weekly summary yet (enter wages and/or daily sales/COGS).")
                else:
                    dfm["gross_profit"] = dfm.get("sales", 0.0) - dfm.get("cogs", 0.0)
                    dfm["gp_pct"] = dfm.apply(
                        lambda r: (r["gross_profit"] / r["sales"] * 100.0) if r.get("sales", 0.0) else 0.0, axis=1
                    )
                    dfm["cogs_pct"] = dfm.apply(
                        lambda r: (r["cogs"] / r["sales"] * 100.0) if r.get("sales", 0.0) else 0.0, axis=1
                    )

                    cols = dfm["week_start"].astype(str).tolist()
                    weekly_metrics = pd.DataFrame(
                        {
                            "Sales $": dfm.get("sales", pd.Series([0.0] * len(cols))).tolist(),
                            "COGS $": dfm.get("cogs", pd.Series([0.0] * len(cols))).tolist(),
                            "COGS%": dfm["cogs_pct"].tolist(),
                            "Gross Profit $": dfm["gross_profit"].tolist(),
                            "GP%": dfm["gp_pct"].tolist(),
                            "Wage $": dfm.get("wage", pd.Series([0.0] * len(cols))).tolist(),
                        },
                        index=cols,
                    ).T

                    st.write("Weekly summary")
                    st.dataframe(_style_metric_table(weekly_metrics, year_label), width="stretch", height=320)

    with tab_daily:
        if selected.id is None:
            st.info("Select an employee with a saved id to enter daily sales/COGS.")
        else:
            days = _date_range_days(start_date, end_date)
            existing = repos.listEmployeeDaily(selected.id, start_date, end_date)
            by_day = {r.day: r for r in existing}
            daily_rows: list[dict[str, object]] = []
            for d in days:
                r = by_day.get(d)
                daily_rows.append(
                    {
                        "employee_id": selected.id,
                        "day": d.isoformat(),
                        "sales": float(r.sales) if r and r.sales is not None else None,
                        "cogs": float(r.cogs) if r and r.cogs is not None else None,
                    }
                )
            daily_df = pd.DataFrame(daily_rows)
            # Show current year in the top-left grid cell by using the index header.
            daily_df.index = [""] * len(daily_df)
            daily_df.index.name = year_label

            st.subheader("Daily summary")
            # Build a full-extent daily summary (days up to end_date), even when some days have no data.
            dfm = pd.DataFrame(daily_df)
            if dfm.empty:
                st.info("No daily summary yet (enter sales/COGS).")
            else:
                dfm["day"] = dfm["day"].astype(str)
                dfm["sales"] = pd.to_numeric(dfm["sales"], errors="coerce").fillna(0.0)
                dfm["cogs"] = pd.to_numeric(dfm["cogs"], errors="coerce").fillna(0.0)
                dfm["gross_profit"] = dfm["sales"] - dfm["cogs"]
                dfm["gp_pct"] = dfm.apply(lambda r: (r["gross_profit"] / r["sales"] * 100.0) if r["sales"] else 0.0, axis=1)
                dfm["cogs_pct"] = dfm.apply(lambda r: (r["cogs"] / r["sales"] * 100.0) if r["sales"] else 0.0, axis=1)

                cols = dfm["day"].tolist()
                daily_metrics = pd.DataFrame(
                    {
                        "Sales $": dfm["sales"].tolist(),
                        "COGS $": dfm["cogs"].tolist(),
                        "COGS%": dfm["cogs_pct"].tolist(),
                        "Gross Profit $": dfm["gross_profit"].tolist(),
                        "GP%": dfm["gp_pct"].tolist(),
                    },
                    index=cols,
                ).T
                st.dataframe(_style_metric_table(daily_metrics, year_label), width="stretch", height=320)

            st.subheader("Daily entry (sales and COGS)")

            edited_daily = st.data_editor(
                daily_df,
                width="stretch",
                height=520,
                hide_index=False,
                num_rows="fixed",
                column_config={
                    "employee_id": st.column_config.NumberColumn("employee_id", disabled=True),
                    "day": st.column_config.TextColumn("day", disabled=True),
                    "sales": st.column_config.NumberColumn("sales", format="%'.2f", step=0.01),
                    "cogs": st.column_config.NumberColumn("cogs", format="%'.2f", step=0.01),
                },
                key=f"daily_editor_{selected.id}",
            )

            if st.button("Save daily sales/COGS", type="primary", width="stretch"):
                rows = []
                for r in pd.DataFrame(edited_daily).to_dict(orient="records"):
                    sales = r.get("sales")
                    cogs = r.get("cogs")
                    sales_empty = sales is None or (isinstance(sales, float) and pd.isna(sales))
                    cogs_empty = cogs is None or (isinstance(cogs, float) and pd.isna(cogs))
                    if sales_empty and cogs_empty:
                        continue
                    rows.append(
                        {
                            "employee_id": int(r["employee_id"]),
                            "day": str(r["day"]),
                            "sales": None if sales_empty else sales,
                            "cogs": None if cogs_empty else cogs,
                        }
                    )
                if rows:
                    from core.employee_facts_source import upsertDaily

                    upsertDaily(repos, rows)
                    st.success(f"Saved {len(rows)} daily rows.")
                else:
                    st.info("No daily values entered.")

    with tab_import:
        st.subheader("Import daily/weekly data")
        st.caption("You can upload files manually now. Automatic collection from CSV will be expanded later.")

        st.write("Configured paths")
        st.code(f"dailyCsvPath: {cfg.dailyCsvPath}\nweeklyCsvPath: {cfg.weeklyCsvPath}")

        src = CsvEmployeeFactsSource()
        col_a, col_b = st.columns([1, 1])
        with col_a:
            if cfg.dailyCsvPath.exists() or cfg.weeklyCsvPath.exists():
                if st.button("Import configured CSV files", type="primary", width="stretch"):
                    res = src.importFiles(repos, cfg.dailyCsvPath, cfg.weeklyCsvPath)
                    st.success(f"Imported daily={res.dailyRows}, weekly={res.weeklyRows} rows.")
            else:
                st.info("Configured CSV files not found yet.")

        with col_b:
            auto = "true" if cfg.autoImportIfExists else "false"
            st.write(f"Auto-import if exists: {auto}")

        st.divider()
        data_dir = _ensure_data_dir(cfg.rootDir)

        up_daily = st.file_uploader("Upload daily CSV (sales/COGS)", type=["csv"], key="upload_daily")
        up_weekly = st.file_uploader("Upload weekly wages CSV", type=["csv"], key="upload_weekly")

        if st.button("Import uploaded files", width="stretch"):
            daily_path = None
            weekly_path = None
            if up_daily is not None:
                daily_path = data_dir / f"manual_{up_daily.name}"
                daily_path.write_bytes(up_daily.getvalue())
            if up_weekly is not None:
                weekly_path = data_dir / f"manual_{up_weekly.name}"
                weekly_path.write_bytes(up_weekly.getvalue())

            if daily_path is None and weekly_path is None:
                st.info("No files uploaded.")
            else:
                res = src.importFiles(repos, daily_path, weekly_path)
                st.success(f"Imported daily={res.dailyRows}, weekly={res.weeklyRows} rows.")

st.subheader("Employee table")

df = pd.DataFrame([e.model_dump() for e in employees])
if df.empty:
    df = pd.DataFrame(
        columns=[
            "id",
            "employeeName",
            "department",
            "role",
            "active",
            "baseWage",
            "baseSales",
            "baseGpPct",
            "baseCommPct",
            "salesGrowthPct2026",
            "wageGrowthPct2026",
            "gpOverride",
            "commOverride",
            "notes",
        ]
    )

df = df.sort_values(by=["employeeName", "id"], na_position="last").reset_index(drop=True)

edited = st.data_editor(
    df,
    width="stretch",
    num_rows="dynamic",
    column_config={
        "id": st.column_config.NumberColumn("id", disabled=True),
        # Editable grid: prefer minus sign for negatives (not parentheses).
        # Use sprintf-js thousands separator via the `'` flag.
        "baseWage": st.column_config.NumberColumn("baseWage", format="%'.2f", step=0.01),
        "baseSales": st.column_config.NumberColumn("baseSales", format="%'.2f", step=0.01),
        "baseGpPct": st.column_config.NumberColumn("baseGpPct", format="%.2f%%", step=0.01),
        "baseCommPct": st.column_config.NumberColumn("baseCommPct", format="%.2f%%", step=0.01),
        "salesGrowthPct2026": st.column_config.NumberColumn(
            "salesGrowthPct2026", format="%.2f%%", step=0.01
        ),
        "wageGrowthPct2026": st.column_config.NumberColumn(
            "wageGrowthPct2026", format="%.2f%%", step=0.01
        ),
        "gpOverride": st.column_config.NumberColumn("gpOverride", format="%.2f%%", step=0.01),
        "commOverride": st.column_config.NumberColumn("commOverride", format="%.2f%%", step=0.01),
    },
    key="employees_editor",
)

col1, col2 = st.columns([1, 1])
with col1:
    if st.button("Save table changes", type="primary", width="stretch"):
        models: list[Employee] = []
        for row in pd.DataFrame(edited).to_dict(orient="records"):
            try:
                models.append(Employee.model_validate(row))
            except Exception:
                continue
        repos.upsertEmployees(models)
        st.success("Saved employees to SQLite.")

with col2:
    delete_ids = st.multiselect(
        "Delete employees by id",
        options=[e.id for e in employees if e.id is not None],
        format_func=lambda x: next((f"{e.employeeName} (id={e.id})" for e in employees if e.id == x), str(x)),
    )
    if st.button("Delete selected", width="stretch") and delete_ids:
        repos.deleteEmployees([int(i) for i in delete_ids])
        st.success("Deleted selected employees.")

st.divider()

st.subheader("Add employee")

with st.form("add_employee"):
    employee_name = st.text_input("Employee name")
    department = st.text_input("Department")
    role = st.text_input("Role")
    active = st.checkbox("Active", value=True)

    base_wage = st.number_input(
        f"Base wage ({cfg.baseReferenceLabel})",
        min_value=0.0,
        value=0.0,
        step=100.0,
    )
    base_sales = st.number_input(
        f"Base sales ({cfg.baseReferenceLabel})",
        min_value=0.0,
        value=0.0,
        step=1000.0,
    )

    base_gp_pct = st.number_input(
        f"Base GP% ({cfg.baseReferenceLabel})",
        min_value=0.0,
        value=0.0,
        step=1.0,
    )
    base_comm_pct = st.number_input(
        f"Base Comm% ({cfg.baseReferenceLabel})",
        min_value=0.0,
        value=0.0,
        step=1.0,
    )

    sales_growth_pct_2026 = st.number_input("2026 Sales Growth %", value=0.0, step=1.0)
    wage_growth_pct_2026 = st.number_input("2026 Wage Growth %", value=0.0, step=1.0)

    notes = st.text_input("Notes")

    submitted = st.form_submit_button("Add")

if submitted:
    e = Employee(
        employeeName=employee_name,
        department=department or None,
        role=role or None,
        active=active,
        baseWage=base_wage,
        baseSales=base_sales,
        baseGpPct=base_gp_pct,
        baseCommPct=base_comm_pct,
        salesGrowthPct2026=sales_growth_pct_2026,
        wageGrowthPct2026=wage_growth_pct_2026,
        notes=notes or None,
    )
    repos.upsertEmployees([e])
    st.success("Employee added.")
