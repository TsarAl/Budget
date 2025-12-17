from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO

import pandas as pd

from excel_table import table_from_sheet


@dataclass(frozen=True)
class WorkbookTables:
    employees: pd.DataFrame
    accounts: pd.DataFrame
    budget_2026: pd.DataFrame
    actuals_2026: pd.DataFrame
    assumptions: pd.DataFrame
    break_even: pd.DataFrame


def load_tables_from_xlsx_bytes(xlsx_bytes: bytes) -> WorkbookTables:
    employees = table_from_sheet(
        xlsx_bytes,
        "Employees",
        header_row=None,
        preferred_tokens=["Employee Name", "Department", "Role", "Active?"],
    ).df

    accounts = table_from_sheet(
        xlsx_bytes,
        "Accounts",
        header_row=None,
        preferred_tokens=["Account #", "Account Name", "Expense Type", "VarFlag (0/1)"],
    ).df

    budget_2026 = table_from_sheet(
        xlsx_bytes,
        "Budget_2026",
        header_row=None,
        preferred_tokens=["Account #", "Account Name", "Section", "Cash Sign"],
    ).df

    actuals_2026 = table_from_sheet(
        xlsx_bytes,
        "Actuals_2026",
        header_row=None,
        preferred_tokens=["Account #", "Account Name", "Section", "Cash Sign"],
    ).df

    assumptions = table_from_sheet(xlsx_bytes, "Assumptions", header_row=None).df

    break_even = table_from_sheet(
        xlsx_bytes,
        "BreakEven",
        header_row=None,
        preferred_tokens=["Salesperson", "Base Sales (Nov-2025)", "BE Sales"],
    ).df

    return WorkbookTables(
        employees=employees,
        accounts=accounts,
        budget_2026=budget_2026,
        actuals_2026=actuals_2026,
        assumptions=assumptions,
        break_even=break_even,
    )
