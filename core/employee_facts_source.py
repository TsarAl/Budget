from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
import re
from typing import Iterable

import pandas as pd

from .models import EmployeeDaily, EmployeeWeeklyWage
from .repository import Repos


@dataclass(frozen=True)
class ImportResult:
    dailyRows: int
    weeklyRows: int


def _normCols(df: pd.DataFrame) -> dict[str, str]:
    """Return a mapping of lowercase->actual column names."""
    return {str(c).strip().lower(): str(c) for c in df.columns}


def _pick(colmap: dict[str, str], *names: str) -> str | None:
    for n in names:
        key = n.strip().lower()
        if key in colmap:
            return colmap[key]
    return None


def _require(df: pd.DataFrame, col: str | None, label: str) -> str:
    if not col:
        raise ValueError(f"Missing required column: {label}")
    return col


def _inferIsoDateFromPath(path: Path) -> date | None:
    """Try to infer an ISO date (YYYY-MM-DD) from a file or folder path."""

    try:
        parts = [path.name]
        parts.extend([p.name for p in path.parents])
    except Exception:
        parts = [str(path)]

    for part in parts:
        m = re.search(r"(\d{4}-\d{2}-\d{2})", str(part))
        if not m:
            continue
        try:
            return date.fromisoformat(m.group(1))
        except Exception:
            continue
    return None


def _normName(s: str) -> str:
    return " ".join((s or "").strip().split()).casefold()


def _baseHeaderToken(s: str) -> str:
    """Normalize column header text for comparisons/mapping."""

    raw = (s or "").strip().lstrip("\ufeff")
    # Undo pandas duplicate suffixes like ".1" / ".2".
    raw = re.sub(r"\.(\d+)$", "", raw)
    return raw


def _sanitizeHeaderToken(s: str) -> str:
    """Sanitize a header into a stable token for mapping."""

    raw = _baseHeaderToken(s)
    raw = raw.replace("%", " pct ")
    raw = re.sub(r"[^A-Za-z0-9]+", "_", raw)
    raw = raw.strip("_").casefold()
    return raw


def _mapHeaderToCanonical(s: str) -> str:
    """Map a raw header to a canonical header used by the importer.

    Notes:
      - This mapping is also used when writing the cleaned CSV back to disk.
      - We intentionally avoid snake_case canonical headers.
    """

    tok = _sanitizeHeaderToken(s)

    # Employee identifiers
    if tok in {"summary_by", "summaryby", "employee", "employee_name", "emp", "name"}:
        return "Employee"
    if tok in {"employee_id", "emp_id", "empid", "employeeid"}:
        return "EmployeeId"

    # Dates
    if tok in {"date", "day", "report_date", "sales_date"}:
        return "date"

    # Amounts
    if tok.startswith("net_sales_amount") or tok in {"net_sales", "sales_amount", "sales", "net_salesamt"}:
        return "sales"

    if tok.startswith("cost_amount") or tok in {"cost_of_goods", "costofgoods", "cost_of_good", "cost", "cogs", "cost_of_goods_amount"}:
        return "Cost of goods"

    # Quantities
    if tok in {"qty_sold", "qtysold", "quantity_sold", "quantity", "qty"}:
        return "QtySold"

    # Default: keep sanitized token
    return tok or "col"


def _isSalesperson(e: object) -> bool:
    """Best-effort salesperson detection from the Employee record.

    There is no explicit salesperson boolean in the Employee model.
    We treat someone as a salesperson if:
      - role/department contains 'sales' (case-insensitive), OR
      - base_sales is set.
    """

    dept = _normName(getattr(e, "department", "") or "")
    role = _normName(getattr(e, "role", "") or "")
    if "sales" in dept or "sales" in role:
        return True
    return getattr(e, "baseSales", None) is not None


def _ensureWarehouseSalesEmployeeId(repos: Repos) -> int:
    targetName = _normName("Warehouse Sales")
    employees = repos.listEmployees()
    for e in employees:
        if _normName(getattr(e, "employeeName", "") or "") == targetName and getattr(e, "id", None) is not None:
            return int(e.id)

    # Create if missing.
    from .models import Employee

    repos.upsertEmployees(
        [
            Employee(
                employeeName="Warehouse Sales",
                department="Warehouse",
                role="Sales",
                active=True,
            )
        ]
    )

    # Re-fetch to get the assigned id.
    employees = repos.listEmployees()
    for e in employees:
        if _normName(getattr(e, "employeeName", "") or "") == targetName and getattr(e, "id", None) is not None:
            return int(e.id)
    raise RuntimeError("Failed to create/find 'Warehouse Sales' employee")


class CsvEmployeeFactsSource:
    """Loads employee actuals from CSV.

    Daily file (sales/COGS):
      - date (YYYY-MM-DD)
      - employee_name or employee_id
      - sales
      - cogs

    Weekly wages file:
      - week_start (YYYY-MM-DD)
      - employee_name or employee_id
      - wage
    """

    def loadDaily(self, repos: Repos, path: Path) -> list[EmployeeDaily]:
        df = pd.read_csv(path)
        df = self._preprocessCsvInplace(df, path)
        colmap = _normCols(df)

        c_date = _pick(colmap, "date", "day")
        c_emp_id = _pick(colmap, "employeeid", "employee id", "emp_id", "empid")
        c_emp_name = _pick(colmap, "employee", "summary by", "name")
        c_sales = _require(df, _pick(colmap, "sales", "sale", "net sales amount"), "sales")
        c_cogs = _require(df, _pick(colmap, "cost of goods", "cost", "cogs", "cost_amount", "cost amount"), "Cost of goods")

        inferred_day = _inferIsoDateFromPath(path) if not c_date else None
        if not c_date and inferred_day is None:
            raise ValueError("Missing required column: date (and could not infer YYYY-MM-DD from filename/folder)")

        employees = repos.listEmployees()
        by_id = {int(e.id): e for e in employees if e.id is not None}
        by_name = {_normName(e.employeeName): e for e in employees if getattr(e, "employeeName", None)}
        warehouseSalesId: int | None = None

        out: list[EmployeeDaily] = []
        for _, r in df.iterrows():
            # Resolve employee
            emp: object | None = None
            if c_emp_id and r.get(c_emp_id) is not None and str(r.get(c_emp_id)).strip() != "":
                emp_id_raw = int(float(r.get(c_emp_id)))
                emp = by_id.get(emp_id_raw)
                if emp is None:
                    raise ValueError(f"Employee not found for employee_id={emp_id_raw}")
            else:
                name = str(r.get(c_emp_name) if c_emp_name else "").strip()
                if not name:
                    raise ValueError("Missing employee identifier (employee_id or employee_name)")
                emp = by_name.get(_normName(name))
                if emp is None:
                    raise ValueError(f"Employee not found: {name}")

            if getattr(emp, "id", None) is None:
                raise ValueError(f"Employee missing id: {getattr(emp, 'employeeName', '')}")

            target_emp_id = int(emp.id)
            if not _isSalesperson(emp):
                if warehouseSalesId is None:
                    warehouseSalesId = _ensureWarehouseSalesEmployeeId(repos)
                target_emp_id = warehouseSalesId

            # Resolve date
            if c_date:
                d = date.fromisoformat(str(r[c_date]).strip()[:10])
            else:
                d = inferred_day  # type: ignore[assignment]

            out.append(
                EmployeeDaily(
                    employeeId=target_emp_id,
                    day=d,
                    sales=r.get(c_sales),
                    cogs=r.get(c_cogs),
                )
            )
        return out

    def loadWeeklyWages(self, repos: Repos, path: Path) -> list[EmployeeWeeklyWage]:
        df = pd.read_csv(path)
        df = self._preprocessCsvInplace(df, path)
        colmap = _normCols(df)

        c_week = _pick(colmap, "weekstart", "week start", "week", "weekof")
        c_emp_id = _pick(colmap, "employeeid", "employee id", "emp_id", "empid")
        c_emp_name = _pick(colmap, "employee", "summary by", "name")
        c_wage = _require(df, _pick(colmap, "wage", "wages"), "wage")

        inferred_week = _inferIsoDateFromPath(path) if not c_week else None
        if not c_week and inferred_week is None:
            raise ValueError("Missing required column: week_start (and could not infer YYYY-MM-DD from filename/folder)")

        employees = repos.listEmployees()
        by_id = {int(e.id): e for e in employees if e.id is not None}
        by_name = {_normName(e.employeeName): e for e in employees if getattr(e, "employeeName", None)}
        warehouseSalesId: int | None = None

        out: list[EmployeeWeeklyWage] = []
        for _, r in df.iterrows():
            emp: object | None = None
            if c_emp_id and r.get(c_emp_id) is not None and str(r.get(c_emp_id)).strip() != "":
                emp_id_raw = int(float(r.get(c_emp_id)))
                emp = by_id.get(emp_id_raw)
                if emp is None:
                    raise ValueError(f"Employee not found for employee_id={emp_id_raw}")
            else:
                name = str(r.get(c_emp_name) if c_emp_name else "").strip()
                if not name:
                    raise ValueError("Missing employee identifier (employee_id or employee_name)")
                emp = by_name.get(_normName(name))
                if emp is None:
                    raise ValueError(f"Employee not found: {name}")

            if getattr(emp, "id", None) is None:
                raise ValueError(f"Employee missing id: {getattr(emp, 'employeeName', '')}")

            target_emp_id = int(emp.id)
            if not _isSalesperson(emp):
                if warehouseSalesId is None:
                    warehouseSalesId = _ensureWarehouseSalesEmployeeId(repos)
                target_emp_id = warehouseSalesId

            if c_week:
                w = date.fromisoformat(str(r[c_week]).strip()[:10])
            else:
                w = inferred_week  # type: ignore[assignment]

            out.append(EmployeeWeeklyWage(employeeId=target_emp_id, weekStart=w, wage=r.get(c_wage)))
        return out

    def _preprocessCsvInplace(self, df: pd.DataFrame, path: Path) -> pd.DataFrame:
        """Remove redundant headers, sanitize/map columns, and save the cleaned CSV in-place."""

        if df.empty:
            return df

        # 1) Drop repeated header rows embedded in the data.
        cols = list(df.columns)
        if cols:
            norm_df = df.fillna("").astype(str).apply(lambda s: s.str.strip().str.casefold())
            match_counts = pd.Series([0] * len(df))
            for c in cols:
                base = _baseHeaderToken(str(c)).strip().casefold()
                sanitized = _sanitizeHeaderToken(str(c))
                # Allow matching either the raw base header or its sanitized token.
                match_counts += norm_df[str(c)].isin({base, sanitized}).astype(int)

            threshold = max(2, int(len(cols) * 0.6))
            redundant_mask = match_counts >= threshold
            if bool(redundant_mask.any()):
                df = df.loc[~redundant_mask].copy()

        # 2) Sanitize + map headers into canonical columns.
        df.columns = [_mapHeaderToCanonical(c) for c in df.columns]

        # 3) Drop duplicate columns (keep first occurrence).
        df = df.loc[:, ~pd.Index(df.columns).duplicated(keep="first")].copy()

        # 4) Save back to same path.
        try:
            df.to_csv(path, index=False)
        except Exception as e:
            raise ValueError(f"Failed to save cleaned CSV before import: {path}") from e

        return df

    def importFiles(self, repos: Repos, dailyPath: Path | None, weeklyPath: Path | None) -> ImportResult:
        dailyRows = 0
        weeklyRows = 0

        dailyFile = self._resolveCsvFile(dailyPath, kind="daily")
        if dailyFile is not None and dailyFile.exists():
            daily = self.loadDaily(repos, dailyFile)
            repos.upsertEmployeeDaily(daily)
            dailyRows = len(daily)

        weeklyFile = self._resolveCsvFile(weeklyPath, kind="weekly")
        if weeklyFile is not None and weeklyFile.exists():
            weekly = self.loadWeeklyWages(repos, weeklyFile)
            repos.upsertEmployeeWeeklyWages(weekly)
            weeklyRows = len(weekly)

        return ImportResult(dailyRows=dailyRows, weeklyRows=weeklyRows)

    def _resolveCsvFile(self, path: Path | None, *, kind: str) -> Path | None:
        """Resolve a CSV file from a configured path.

        Supports:
          - Direct file path
          - Directory path containing one or more CSVs (auto-detect by header)
        """

        if path is None:
            return None
        if path.is_file():
            return path
        if not path.exists() or not path.is_dir():
            return None

        candidates = sorted([p for p in path.glob("*.csv") if p.is_file()])
        if not candidates:
            return None

        best: tuple[int, Path] | None = None
        for fp in candidates:
            try:
                header = pd.read_csv(fp, nrows=0)
            except Exception:
                continue

            colmap = _normCols(header)
            score = 0
            has_emp = bool(
                _pick(colmap, "employeeid", "employee id", "emp_id", "empid")
                or _pick(colmap, "employee", "name", "summary by")
            )
            if has_emp:
                score += 1

            if kind == "daily":
                if _pick(colmap, "date", "day"):
                    score += 1
                if _pick(colmap, "sales", "sale", "net sales amount"):
                    score += 1
                if _pick(colmap, "cost of goods", "cogs", "cost", "cost_amount", "cost amount"):
                    score += 1
            elif kind == "weekly":
                if _pick(colmap, "weekstart", "week start", "week", "weekof"):
                    score += 1
                if _pick(colmap, "wage", "wages"):
                    score += 1
            else:
                return None

            if best is None or score > best[0]:
                best = (score, fp)

        if best is None:
            return None

        # Require at least employee-id/name + one domain column.
        if kind == "daily" and best[0] < 3:
            return None
        if kind == "weekly" and best[0] < 2:
            return None

        return best[1]


def upsertDaily(repos: Repos, rows: Iterable[dict]) -> int:
    items: list[EmployeeDaily] = []
    for r in rows:
        items.append(EmployeeDaily.model_validate(r))
    repos.upsertEmployeeDaily(items)
    return len(items)

def upsertWeeklyWages(repos: Repos, rows: Iterable[dict]) -> int:
    items: list[EmployeeWeeklyWage] = []
    for r in rows:
        items.append(EmployeeWeeklyWage.model_validate(r))
    repos.upsertEmployeeWeeklyWages(items)
    return len(items)
