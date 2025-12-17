from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

from core.config import loadConfig


ROOT_DIR = Path(__file__).resolve().parent


def main() -> None:
    cfg = loadConfig(ROOT_DIR)
    xlsx_path = Path(sys.argv[1]) if len(sys.argv) > 1 else cfg.defaultXlsxPath
    if xlsx_path is None:
        raise SystemExit("Provide an .xlsx path arg or set [data] defaultXlsxPath in config.ini")

    if not xlsx_path.exists():
        raise SystemExit(f"File not found: {xlsx_path}")

    xl = pd.ExcelFile(xlsx_path)
    print("sheets:", xl.sheet_names)

    for s in xl.sheet_names:
        raw = pd.read_excel(xlsx_path, sheet_name=s, header=None, dtype=object)
        print(f"\n--- {s} ---")
        print("raw shape", raw.shape)
        # show first 8 rows for header detection
        preview = raw.head(8)
        print(preview.to_string(index=False, header=False))


if __name__ == "__main__":
    main()
