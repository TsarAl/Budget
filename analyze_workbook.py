from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

from excel_table import table_from_sheet

from core.config import loadConfig


ROOT_DIR = Path(__file__).resolve().parent

KEY_SHEETS = ["Employees", "Accounts", "Budget_2026", "Actuals_2026", "Assumptions", "BreakEven"]


def main() -> None:
    cfg = loadConfig(ROOT_DIR)
    xlsx_path = Path(sys.argv[1]) if len(sys.argv) > 1 else cfg.defaultXlsxPath
    if xlsx_path is None:
        raise SystemExit("Provide an .xlsx path arg or set [data] defaultXlsxPath in config.ini")
    data = xlsx_path.read_bytes()

    for sheet in KEY_SHEETS:
        preferred = []
        if "employee" in sheet.lower():
            preferred = ["Employee Name", "Department", "Role", "Active?"]
        if "budget" in sheet.lower() or "actual" in sheet.lower():
            preferred = ["Account #", "Account Name", "Section", "Cash Sign"]
        if sheet.lower() == "accounts":
            preferred = ["Account #", "Account Name", "Expense Type", "VarFlag (0/1)"]

        view = table_from_sheet(data, sheet, header_row=None, preferred_tokens=preferred)
        df = view.df

        print(f"\n=== {sheet} ===")
        print("header_row:", view.header_row)
        print("shape:", df.shape)
        print("columns:")
        for c in df.columns:
            print(" -", c)

        print("\nhead:")
        print(df.head(5).to_string(index=False))


if __name__ == "__main__":
    main()
