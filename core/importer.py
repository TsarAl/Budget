from __future__ import annotations

from pathlib import Path

import pandas as pd

from .db import connect, migrate
from .models import Account, ActualLine, Assumption, BreakEvenLine, BudgetLine, Employee
from .repository import Repos
from .workbook import load_tables_from_xlsx_bytes


def import_workbook_to_sqlite(*, xlsx_bytes: bytes, db_path: Path, source_name: str) -> None:
    conn = connect(db_path)
    migrate(conn)

    tables = load_tables_from_xlsx_bytes(xlsx_bytes)

    # Employees: keep only model columns; drop filler 'Column*'
    employees_df = tables.employees[[c for c in tables.employees.columns if not c.startswith("Column")]].copy()
    employees: list[Employee] = []
    for _, row in employees_df.iterrows():
        try:
            employees.append(Employee.model_validate(row.to_dict(), from_attributes=False))
        except Exception:
            # Skip blank/invalid rows
            continue

    accounts: list[Account] = []
    for _, row in tables.accounts.iterrows():
        try:
            accounts.append(Account.model_validate(row.to_dict(), from_attributes=False))
        except Exception:
            continue

    budget_lines: list[BudgetLine] = []
    for _, row in tables.budget_2026.iterrows():
        try:
            budget_lines.append(BudgetLine.model_validate(row.to_dict(), from_attributes=False))
        except Exception:
            continue

    actual_lines: list[ActualLine] = []
    for _, row in tables.actuals_2026.iterrows():
        try:
            actual_lines.append(ActualLine.model_validate(row.to_dict(), from_attributes=False))
        except Exception:
            continue

    assumptions: list[Assumption] = []
    # Assumptions sheet in this workbook is 2 columns but headers are dynamic; normalize to key/value
    if tables.assumptions.shape[1] >= 2:
        cols = list(tables.assumptions.columns[:2])
        for _, row in tables.assumptions.iterrows():
            key = row.get(cols[0])
            val = row.get(cols[1])
            try:
                assumptions.append(Assumption(key=key, value=None if pd.isna(val) else str(val)))
            except Exception:
                continue

    break_even_lines: list[BreakEvenLine] = []
    for _, row in tables.break_even.iterrows():
        try:
            break_even_lines.append(BreakEvenLine.model_validate(row.to_dict(), from_attributes=False))
        except Exception:
            continue

    repos = Repos(conn)
    repos.upsertEmployees([])  # ensures table exists
    conn.execute("DELETE FROM employees")
    conn.commit()
    repos.upsertEmployees(employees)

    repos.replaceAccounts(accounts)
    repos.replaceBudgetLines(budget_lines)
    repos.replaceActualLines(actual_lines)
    repos.replaceAssumptions(assumptions)
    repos.replaceBreakEven(break_even_lines)

    conn.execute(
        "INSERT INTO meta(key,value) VALUES('source_name', ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (source_name,),
    )
    conn.commit()
    conn.close()
