from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

import pandas as pd

from .months import MONTHS_2026
from .models import Employee
from .repository import Repos


@dataclass(frozen=True)
class MonthlySummary:
    table: pd.DataFrame


def monthly_budget_summary(repos: Repos) -> MonthlySummary:
    lines = repos.listBudgetLines()
    if not lines:
        return MonthlySummary(table=pd.DataFrame())

    rows: list[dict[str, float]] = []
    for l in lines:
        cashSign = l.cashSign or 0
        r: dict[str, float] = {"accountNo": l.accountNo, "accountName": l.accountName, "cashSign": cashSign}
        for m in MONTHS_2026:
            col = m.lower().replace("-", "")
            v = getattr(l, col)
            r[m] = float(v) if v is not None else 0.0
            r[f"signed_{m}"] = r[m] * cashSign
        rows.append(r)

    df = pd.DataFrame(rows)
    totals = {m: float(df[f"signed_{m}"].sum()) for m in MONTHS_2026}
    out = pd.DataFrame({"month": list(MONTHS_2026), "netBudget": [totals[m] for m in MONTHS_2026]})
    return MonthlySummary(table=out)


def cash_in_out_budget(repos: Repos) -> MonthlySummary:
    lines = repos.listBudgetLines()
    if not lines:
        return MonthlySummary(table=pd.DataFrame())

    rows: list[dict[str, float]] = []
    for l in lines:
        cashSign = l.cashSign or 0
        for m in MONTHS_2026:
            col = m.lower().replace("-", "")
            v = getattr(l, col)
            amt = float(v) if v is not None else 0.0
            rows.append({"month": m, "cashIn": amt if cashSign > 0 else 0.0, "cashOut": amt if cashSign < 0 else 0.0})

    df = pd.DataFrame(rows)
    out = df.groupby("month", as_index=False).sum(numeric_only=True)
    out["net"] = out["cashIn"] + out["cashOut"]
    return MonthlySummary(table=out)


def simple_break_even(repos: Repos) -> float | None:
    """A simple break-even estimate.

    Uses:
    - Fixed costs: sum of budget lines with cash_sign < 0 and (var_flag==0 or expense_type==Fixed) when available.
    - Contribution margin ratio: from assumptions if present, otherwise fallback to 0.25.

    Returns annual break-even sales estimate.
    """

    accounts = {a.accountNo: a for a in repos.listAccounts()}
    lines = repos.listBudgetLines()
    if not lines:
        return None

    fixed_total = 0.0
    for l in lines:
        if (l.cashSign or 0) >= 0:
            continue
        acct = accounts.get(l.accountNo)
        is_fixed = False
        if acct is not None:
            if (acct.varFlag is not None and acct.varFlag == 0) or (acct.expenseType == "Fixed"):
                is_fixed = True
        if not is_fixed:
            continue

        for m in MONTHS_2026:
            col = m.lower().replace("-", "")
            v = getattr(l, col)
            fixed_total += float(v) if v is not None else 0.0

    # Try to infer contribution margin from assumptions (if user enters one)
    cm = None
    for a in repos.listAssumptions():
        if a.key.strip().lower() in {"contribution margin %", "contribution margin", "cm%"}:
            try:
                cm = float(a.value) / 100.0
            except Exception:
                cm = None

    cm = cm if cm and cm > 0 else 0.25
    be_sales = abs(fixed_total) / cm if cm else None
    return be_sales


def employee_monthly_view(employee: Employee) -> pd.DataFrame:
    """Return a transposed (metrics x months) table for a single employee.

    Assumptions (simple + explainable):
    - Monthly wage and sales are constant across 2026, based on base values and growth %.
    - Percent inputs are interpreted as whole percentages (e.g., 5 means 5%).
    - GP% and Comm% use overrides when provided; otherwise base values.
    """

    base_wage = float(employee.baseWage) if employee.baseWage is not None else 0.0
    base_sales = float(employee.baseSales) if employee.baseSales is not None else 0.0

    sales_growth = (employee.salesGrowthPct2026 or 0.0) / 100.0
    wage_growth = (employee.wageGrowthPct2026 or 0.0) / 100.0

    gp_pct = employee.gpOverride
    if gp_pct is None:
        gp_pct = employee.baseGpPct
    gp_pct = (gp_pct or 0.0) / 100.0

    comm_pct = employee.commOverride
    if comm_pct is None:
        comm_pct = employee.baseCommPct
    comm_pct = (comm_pct or 0.0) / 100.0

    wage = base_wage * (1.0 + wage_growth)
    sales = base_sales * (1.0 + sales_growth)
    gross_profit = sales * gp_pct
    cogs = sales - gross_profit
    commission = gross_profit * comm_pct
    contribution = gross_profit - commission
    contribution_margin_pct = (contribution / sales) if sales else 0.0
    net_after_wage = contribution - wage
    cogs_pct = (cogs / sales) if sales else 0.0
    net_margin_pct = (net_after_wage / sales) if sales else 0.0

    metrics = {
        "Sales $": sales,
        "COGS $": cogs,
        "COGS%": cogs_pct * 100.0,
        "Gross Profit $": gross_profit,
        "Wage $": wage,
        "Commission $": commission,
        "Contribution $": contribution,
        "Net After Wage $": net_after_wage,
        "GP%": gp_pct * 100.0,
        "Comm%": comm_pct * 100.0,
        "Contribution Margin %": contribution_margin_pct * 100.0,
        "Net Margin %": net_margin_pct * 100.0,
    }

    out = pd.DataFrame({m: [v] * len(MONTHS_2026) for m, v in metrics.items()}, index=list(MONTHS_2026))
    out.index.name = "Month"
    # Transpose: metrics rows, months columns.
    out = out.T
    out.columns = list(MONTHS_2026)
    return out


def employee_daily_view(repos: Repos, employee: Employee, start: date, end: date) -> pd.DataFrame:
    """Metrics x days table (Sales/COGS/GP and %) ending at `end`."""
    if employee.id is None:
        return pd.DataFrame()

    rows = repos.listEmployeeDaily(employee.id, start, end)
    if not rows:
        return pd.DataFrame()

    df = pd.DataFrame(
        {
            "day": [r.day for r in rows],
            "sales": [float(r.sales) if r.sales is not None else 0.0 for r in rows],
            "cogs": [float(r.cogs) if r.cogs is not None else 0.0 for r in rows],
        }
    )
    df = df.groupby("day", as_index=False).sum(numeric_only=True)
    df = df.sort_values("day").reset_index(drop=True)
    df["gross_profit"] = df["sales"] - df["cogs"]
    df["gp_pct"] = df.apply(lambda r: (r["gross_profit"] / r["sales"] * 100.0) if r["sales"] else 0.0, axis=1)
    df["cogs_pct"] = df.apply(lambda r: (r["cogs"] / r["sales"] * 100.0) if r["sales"] else 0.0, axis=1)

    cols = [d.isoformat() for d in df["day"].tolist()]
    metrics = {
        "Sales $": df["sales"].tolist(),
        "COGS $": df["cogs"].tolist(),
        "COGS%": df["cogs_pct"].tolist(),
        "Gross Profit $": df["gross_profit"].tolist(),
        "GP%": df["gp_pct"].tolist(),
    }
    out = pd.DataFrame(metrics, index=cols).T
    return out


def employee_weekly_view(repos: Repos, employee: Employee, start: date, end: date) -> pd.DataFrame:
    """Metrics x weeks table (Sales/COGS/GP and Wage) ending at `end`.

    Weeks are anchored by `week_start` (as stored for wages). Sales/COGS are aggregated into the same week buckets.
    """
    if employee.id is None:
        return pd.DataFrame()

    dailies = repos.listEmployeeDaily(employee.id, start, end)
    wages = repos.listEmployeeWeeklyWages(employee.id, start, end)

    def weekStart(d: date) -> date:
        return d - timedelta(days=d.weekday())

    sales_rows: list[dict[str, object]] = []
    for r in dailies:
        sales_rows.append(
            {
                "weekStart": weekStart(r.day),
                "sales": float(r.sales) if r.sales is not None else 0.0,
                "cogs": float(r.cogs) if r.cogs is not None else 0.0,
            }
        )
    df_sales = pd.DataFrame(sales_rows) if sales_rows else pd.DataFrame(columns=["weekStart", "sales", "cogs"])
    if not df_sales.empty:
        df_sales = df_sales.groupby("weekStart", as_index=False).sum(numeric_only=True)
    else:
        df_sales = pd.DataFrame(columns=["weekStart", "sales", "cogs"])

    df_wage = pd.DataFrame(
        {
            "weekStart": [r.weekStart for r in wages],
            "wage": [float(r.wage) if r.wage is not None else 0.0 for r in wages],
        }
    )
    if df_wage.empty:
        df_wage = pd.DataFrame(columns=["weekStart", "wage"])
    else:
        df_wage = df_wage.groupby("weekStart", as_index=False).sum(numeric_only=True)

    df = pd.merge(df_sales, df_wage, on="weekStart", how="outer").fillna(0.0)
    if df.empty:
        return pd.DataFrame()

    df = df.sort_values("weekStart").reset_index(drop=True)
    df["gross_profit"] = df["sales"] - df["cogs"]
    df["gp_pct"] = df.apply(lambda r: (r["gross_profit"] / r["sales"] * 100.0) if r["sales"] else 0.0, axis=1)
    df["cogs_pct"] = df.apply(lambda r: (r["cogs"] / r["sales"] * 100.0) if r["sales"] else 0.0, axis=1)

    cols = [d.isoformat() for d in df["weekStart"].tolist()]
    metrics = {
        "Sales $": df["sales"].tolist(),
        "COGS $": df["cogs"].tolist(),
        "COGS%": df["cogs_pct"].tolist(),
        "Gross Profit $": df["gross_profit"].tolist(),
        "GP%": df["gp_pct"].tolist(),
        "Wage $": df["wage"].tolist(),
    }
    out = pd.DataFrame(metrics, index=cols).T
    return out


def employee_monthly_actuals_view(repos: Repos, employee: Employee, start: date, end: date) -> pd.DataFrame:
    """Metrics x months table derived from daily sales/COGS and weekly wages."""
    if employee.id is None:
        return pd.DataFrame()

    dailies = repos.listEmployeeDaily(employee.id, start, end)
    wages = repos.listEmployeeWeeklyWages(employee.id, start, end)

    if not dailies and not wages:
        return pd.DataFrame()

    df_daily = pd.DataFrame(
        {
            "day": [r.day for r in dailies],
            "sales": [float(r.sales) if r.sales is not None else 0.0 for r in dailies],
            "cogs": [float(r.cogs) if r.cogs is not None else 0.0 for r in dailies],
        }
    )
    if df_daily.empty:
        df_daily = pd.DataFrame(columns=["day", "sales", "cogs"])

    df_wage = pd.DataFrame(
        {
            "weekStart": [r.weekStart for r in wages],
            "wage": [float(r.wage) if r.wage is not None else 0.0 for r in wages],
        }
    )
    if df_wage.empty:
        df_wage = pd.DataFrame(columns=["weekStart", "wage"])

    if not df_daily.empty:
        df_daily["month_start"] = df_daily["day"].apply(lambda d: date(d.year, d.month, 1))
        m_sales = df_daily.groupby("month_start", as_index=False).sum(numeric_only=True)
    else:
        m_sales = pd.DataFrame(columns=["month_start", "sales", "cogs"])

    if not df_wage.empty:
        df_wage["month_start"] = df_wage["weekStart"].apply(lambda d: date(d.year, d.month, 1))
        m_wage = df_wage.groupby("month_start", as_index=False).sum(numeric_only=True)
    else:
        m_wage = pd.DataFrame(columns=["month_start", "wage"])

    df = pd.merge(m_sales, m_wage, on="month_start", how="outer")
    for c in ["sales", "cogs", "wage"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0.0)

    df["month"] = df["month_start"].apply(lambda d: d.strftime("%b-%Y"))
    df["gross_profit"] = df["sales"] - df["cogs"]
    df["gp_pct"] = df.apply(lambda r: (r["gross_profit"] / r["sales"] * 100.0) if r["sales"] else 0.0, axis=1)
    df["cogs_pct"] = df.apply(lambda r: (r["cogs"] / r["sales"] * 100.0) if r["sales"] else 0.0, axis=1)

    # Optional commission based on employee's stored % (whole percent input).
    comm_pct = employee.commOverride
    if comm_pct is None:
        comm_pct = employee.baseCommPct
    comm_pct = (comm_pct or 0.0) / 100.0
    df["commission"] = df["gross_profit"] * comm_pct
    df["net_after_wage"] = df["gross_profit"] - df["commission"] - df["wage"]
    df["net_margin_pct"] = df.apply(lambda r: (r["net_after_wage"] / r["sales"] * 100.0) if r["sales"] else 0.0, axis=1)

    df = df.sort_values("month_start").reset_index(drop=True)

    cols = df["month"].tolist()
    metrics = {
        "Sales $": df["sales"].tolist(),
        "COGS $": df["cogs"].tolist(),
        "COGS%": df["cogs_pct"].tolist(),
        "Gross Profit $": df["gross_profit"].tolist(),
        "Wage $": df["wage"].tolist(),
        "Commission $": df["commission"].tolist(),
        "Net After Wage $": df["net_after_wage"].tolist(),
        "GP%": df["gp_pct"].tolist(),
        "Comm%": [comm_pct * 100.0] * len(cols),
        "Net Margin %": df["net_margin_pct"].tolist(),
    }

    out = pd.DataFrame(metrics, index=cols).T
    return out
