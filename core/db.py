from __future__ import annotations

import sqlite3
from pathlib import Path


SCHEMA_VERSION = 2


def _tableExists(conn: sqlite3.Connection, tableName: str) -> bool:
    row = conn.execute(
        "SELECT name FROM sqlite_master WHERE type IN ('table','view') AND name = ?",
        (tableName,),
    ).fetchone()
    return row is not None


def _columnExists(conn: sqlite3.Connection, tableName: str, columnName: str) -> bool:
    try:
        cols = conn.execute(f"PRAGMA table_info({tableName})").fetchall()
    except Exception:
        return False
    return any((r[1] == columnName) for r in cols)


def _getMetaValue(conn: sqlite3.Connection, key: str) -> str | None:
    try:
        row = conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
    except Exception:
        return None
    return row[0] if row else None


def _setMetaValue(conn: sqlite3.Connection, key: str, value: str) -> None:
    conn.execute(
        "INSERT INTO meta(key,value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
        (key, value),
    )


def _createSchemaV2(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS meta (
            key TEXT PRIMARY KEY,
            value TEXT
        )
        """
    )

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS employees (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            employeeName TEXT NOT NULL,
            department TEXT,
            role TEXT,
            active INTEGER,
            baseWage REAL,
            baseSales REAL,
            baseGpPct REAL,
            baseCommPct REAL,
            salesGrowthPct2026 REAL,
            wageGrowthPct2026 REAL,
            gpOverride REAL,
            commOverride REAL,
            notes TEXT
        )
        """
    )

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS accounts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            accountNo INTEGER NOT NULL,
            accountName TEXT NOT NULL,
            section TEXT,
            cashSign INTEGER,
            expenseType TEXT,
            varFlag INTEGER
        )
        """
    )

    monthCols = ",\n".join(
        [
            "jan2026 REAL",
            "feb2026 REAL",
            "mar2026 REAL",
            "apr2026 REAL",
            "may2026 REAL",
            "jun2026 REAL",
            "jul2026 REAL",
            "aug2026 REAL",
            "sep2026 REAL",
            "oct2026 REAL",
            "nov2026 REAL",
            "dec2026 REAL",
        ]
    )

    conn.execute(
        f"""
        CREATE TABLE IF NOT EXISTS budgetLines (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            accountNo INTEGER NOT NULL,
            accountName TEXT NOT NULL,
            section TEXT,
            cashSign INTEGER,
            baseAmount REAL,
            {monthCols}
        )
        """
    )

    conn.execute(
        f"""
        CREATE TABLE IF NOT EXISTS actualLines (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            accountNo INTEGER NOT NULL,
            accountName TEXT NOT NULL,
            section TEXT,
            cashSign INTEGER,
            baselineAmount REAL,
            {monthCols}
        )
        """
    )

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS assumptions (
            key TEXT PRIMARY KEY,
            value TEXT
        )
        """
    )

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS breakEven (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            salesperson TEXT NOT NULL,
            baseSales REAL,
            salesAdjPct REAL,
            salesOverride REAL,
            scenarioSales REAL,
            gpPctScenario REAL,
            commPctScenario REAL,
            contributionPerSales REAL,
            allocatedFixed REAL,
            beSales REAL
        )
        """
    )

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS employeeDaily (
            employeeId INTEGER NOT NULL,
            day TEXT NOT NULL,
            sales REAL,
            cogs REAL,
            PRIMARY KEY (employeeId, day),
            FOREIGN KEY (employeeId) REFERENCES employees(id) ON DELETE CASCADE
        )
        """
    )

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS employeeWeeklyWages (
            employeeId INTEGER NOT NULL,
            weekStart TEXT NOT NULL,
            wage REAL,
            PRIMARY KEY (employeeId, weekStart),
            FOREIGN KEY (employeeId) REFERENCES employees(id) ON DELETE CASCADE
        )
        """
    )


def _migrateV1ToV2(conn: sqlite3.Connection) -> None:
    """In-place migration from legacy snake_case schema to schema v2.

    Legacy tables are preserved by renaming them to camelCase 'legacy*' names
    (no underscores), then v2 tables are created and populated.
    """

    if not _tableExists(conn, "meta"):
        # ensure meta exists in legacy DB as well
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS meta (
                key TEXT PRIMARY KEY,
                value TEXT
            )
            """
        )

    # Fast skip if already migrated
    if _columnExists(conn, "employees", "employeeName") and _tableExists(conn, "employeeDaily"):
        return

    conn.execute("PRAGMA foreign_keys = OFF")
    conn.execute("BEGIN")
    try:
        legacyRenames: list[tuple[str, str]] = [
            ("employees", "legacyEmployees"),
            ("accounts", "legacyAccounts"),
            ("budget_lines", "legacyBudgetLines"),
            ("actual_lines", "legacyActualLines"),
            ("assumptions", "legacyAssumptions"),
            ("break_even", "legacyBreakEven"),
            ("employee_daily", "legacyEmployeeDaily"),
            ("employee_weekly_wages", "legacyEmployeeWeeklyWages"),
        ]

        for oldName, newName in legacyRenames:
            if _tableExists(conn, oldName):
                conn.execute(f"ALTER TABLE {oldName} RENAME TO {newName}")

        _createSchemaV2(conn)

        if _tableExists(conn, "legacyEmployees"):
            conn.execute(
                """
                INSERT INTO employees (
                    id, employeeName, department, role, active,
                    baseWage, baseSales, baseGpPct, baseCommPct,
                    salesGrowthPct2026, wageGrowthPct2026,
                    gpOverride, commOverride, notes
                )
                SELECT
                    id, employee_name, department, role, active,
                    base_wage, base_sales, base_gp_pct, base_comm_pct,
                    sales_growth_pct_2026, wage_growth_pct_2026,
                    gp_override, comm_override, notes
                FROM legacyEmployees
                """
            )

        if _tableExists(conn, "legacyAccounts"):
            conn.execute(
                """
                INSERT INTO accounts (id, accountNo, accountName, section, cashSign, expenseType, varFlag)
                SELECT id, account_no, account_name, section, cash_sign, expense_type, var_flag
                FROM legacyAccounts
                """
            )

        if _tableExists(conn, "legacyBudgetLines"):
            conn.execute(
                """
                INSERT INTO budgetLines (
                    id, accountNo, accountName, section, cashSign, baseAmount,
                    jan2026, feb2026, mar2026, apr2026, may2026, jun2026,
                    jul2026, aug2026, sep2026, oct2026, nov2026, dec2026
                )
                SELECT
                    id, account_no, account_name, section, cash_sign, base_amount,
                    jan_2026, feb_2026, mar_2026, apr_2026, may_2026, jun_2026,
                    jul_2026, aug_2026, sep_2026, oct_2026, nov_2026, dec_2026
                FROM legacyBudgetLines
                """
            )

        if _tableExists(conn, "legacyActualLines"):
            conn.execute(
                """
                INSERT INTO actualLines (
                    id, accountNo, accountName, section, cashSign, baselineAmount,
                    jan2026, feb2026, mar2026, apr2026, may2026, jun2026,
                    jul2026, aug2026, sep2026, oct2026, nov2026, dec2026
                )
                SELECT
                    id, account_no, account_name, section, cash_sign, baseline_amount,
                    jan_2026, feb_2026, mar_2026, apr_2026, may_2026, jun_2026,
                    jul_2026, aug_2026, sep_2026, oct_2026, nov_2026, dec_2026
                FROM legacyActualLines
                """
            )

        if _tableExists(conn, "legacyAssumptions"):
            conn.execute("INSERT INTO assumptions (key, value) SELECT key, value FROM legacyAssumptions")

        if _tableExists(conn, "legacyBreakEven"):
            conn.execute(
                """
                INSERT INTO breakEven (
                    id, salesperson, baseSales, salesAdjPct, salesOverride, scenarioSales,
                    gpPctScenario, commPctScenario, contributionPerSales, allocatedFixed, beSales
                )
                SELECT
                    id, salesperson, base_sales, sales_adj_pct, sales_override, scenario_sales,
                    gp_pct_scenario, comm_pct_scenario, contribution_per_sales, allocated_fixed, be_sales
                FROM legacyBreakEven
                """
            )

        if _tableExists(conn, "legacyEmployeeDaily"):
            conn.execute(
                """
                INSERT INTO employeeDaily (employeeId, day, sales, cogs)
                SELECT employee_id, day, sales, cogs
                FROM legacyEmployeeDaily
                """
            )

        if _tableExists(conn, "legacyEmployeeWeeklyWages"):
            conn.execute(
                """
                INSERT INTO employeeWeeklyWages (employeeId, weekStart, wage)
                SELECT employee_id, week_start, wage
                FROM legacyEmployeeWeeklyWages
                """
            )

        _setMetaValue(conn, "schemaVersion", str(SCHEMA_VERSION))
        conn.execute("COMMIT")
    except Exception:
        conn.execute("ROLLBACK")
        raise
    finally:
        conn.execute("PRAGMA foreign_keys = ON")


def connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    # Streamlit pages may run in different threads; allow the same connection
    # to be used across those threads.
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def migrate(conn: sqlite3.Connection) -> None:
    # Ensure meta exists first.
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS meta (
            key TEXT PRIMARY KEY,
            value TEXT
        )
        """
    )

    # Run migration if needed.
    schemaVersionRaw = _getMetaValue(conn, "schemaVersion")
    schemaVersion = int(schemaVersionRaw) if schemaVersionRaw and schemaVersionRaw.isdigit() else 1

    if schemaVersion < SCHEMA_VERSION or _columnExists(conn, "employees", "employee_name"):
        _migrateV1ToV2(conn)

    _createSchemaV2(conn)
    _setMetaValue(conn, "schemaVersion", str(SCHEMA_VERSION))
    conn.commit()
