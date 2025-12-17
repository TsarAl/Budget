from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import Any, Iterable

from datetime import date

from .models import (
    Account,
    ActualLine,
    Assumption,
    BreakEvenLine,
    BudgetLine,
    Employee,
    EmployeeDaily,
    EmployeeWeeklyWage,
)


@dataclass(frozen=True)
class Repos:
    conn: sqlite3.Connection

    def listEmployees(self) -> list[Employee]:
        rows = self.conn.execute("SELECT * FROM employees ORDER BY employeeName").fetchall()
        return [Employee(**dict(r)) for r in rows]

    def upsertEmployees(self, employees: Iterable[Employee]) -> None:
        for e in employees:
            if e.id is None:
                self.conn.execute(
                    """
                    INSERT INTO employees (
                        employeeName, department, role, active,
                        baseWage, baseSales, baseGpPct, baseCommPct,
                        salesGrowthPct2026, wageGrowthPct2026,
                        gpOverride, commOverride, notes
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """.strip(),
                    (
                        e.employeeName,
                        e.department,
                        e.role,
                        1 if e.active else 0,
                        float(e.baseWage) if e.baseWage is not None else None,
                        float(e.baseSales) if e.baseSales is not None else None,
                        e.baseGpPct,
                        e.baseCommPct,
                        e.salesGrowthPct2026,
                        e.wageGrowthPct2026,
                        e.gpOverride,
                        e.commOverride,
                        e.notes,
                    ),
                )
            else:
                self.conn.execute(
                    """
                    UPDATE employees SET
                        employeeName=?, department=?, role=?, active=?,
                        baseWage=?, baseSales=?, baseGpPct=?, baseCommPct=?,
                        salesGrowthPct2026=?, wageGrowthPct2026=?,
                        gpOverride=?, commOverride=?, notes=?
                    WHERE id=?
                    """.strip(),
                    (
                        e.employeeName,
                        e.department,
                        e.role,
                        1 if e.active else 0,
                        float(e.baseWage) if e.baseWage is not None else None,
                        float(e.baseSales) if e.baseSales is not None else None,
                        e.baseGpPct,
                        e.baseCommPct,
                        e.salesGrowthPct2026,
                        e.wageGrowthPct2026,
                        e.gpOverride,
                        e.commOverride,
                        e.notes,
                        e.id,
                    ),
                )
        self.conn.commit()

    def deleteEmployees(self, ids: list[int]) -> None:
        if not ids:
            return
        q = "DELETE FROM employees WHERE id IN (%s)" % ",".join(["?"] * len(ids))
        self.conn.execute(q, ids)
        self.conn.commit()

    def listEmployeeDaily(self, employeeId: int, start: date, end: date) -> list[EmployeeDaily]:
        rows = self.conn.execute(
            """
            SELECT employeeId, day, sales, cogs
            FROM employeeDaily
            WHERE employeeId = ? AND day >= ? AND day <= ?
            ORDER BY day
            """.strip(),
            (employeeId, start.isoformat(), end.isoformat()),
        ).fetchall()
        return [EmployeeDaily(**dict(r)) for r in rows]

    def upsertEmployeeDaily(self, items: Iterable[EmployeeDaily]) -> None:
        for it in items:
            self.conn.execute(
                """
                INSERT INTO employeeDaily (employeeId, day, sales, cogs)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(employeeId, day) DO UPDATE SET
                    sales = excluded.sales,
                    cogs = excluded.cogs
                """.strip(),
                (
                    it.employeeId,
                    it.day.isoformat(),
                    float(it.sales) if it.sales is not None else None,
                    float(it.cogs) if it.cogs is not None else None,
                ),
            )
        self.conn.commit()

    def listEmployeeWeeklyWages(self, employeeId: int, start: date, end: date) -> list[EmployeeWeeklyWage]:
        rows = self.conn.execute(
            """
            SELECT employeeId, weekStart, wage
            FROM employeeWeeklyWages
            WHERE employeeId = ? AND weekStart >= ? AND weekStart <= ?
            ORDER BY weekStart
            """.strip(),
            (employeeId, start.isoformat(), end.isoformat()),
        ).fetchall()
        return [EmployeeWeeklyWage(**dict(r)) for r in rows]

    def upsertEmployeeWeeklyWages(self, items: Iterable[EmployeeWeeklyWage]) -> None:
        for it in items:
            self.conn.execute(
                """
                INSERT INTO employeeWeeklyWages (employeeId, weekStart, wage)
                VALUES (?, ?, ?)
                ON CONFLICT(employeeId, weekStart) DO UPDATE SET
                    wage = excluded.wage
                """.strip(),
                (
                    it.employeeId,
                    it.weekStart.isoformat(),
                    float(it.wage) if it.wage is not None else None,
                ),
            )
        self.conn.commit()

    def listAccounts(self) -> list[Account]:
        rows = self.conn.execute("SELECT * FROM accounts ORDER BY accountNo").fetchall()
        return [Account(**dict(r)) for r in rows]

    def replaceAccounts(self, accounts: Iterable[Account]) -> None:
        self.conn.execute("DELETE FROM accounts")
        for a in accounts:
            self.conn.execute(
                """
                INSERT INTO accounts (accountNo, accountName, section, cashSign, expenseType, varFlag)
                VALUES (?, ?, ?, ?, ?, ?)
                """.strip(),
                (a.accountNo, a.accountName, a.section, a.cashSign, a.expenseType, a.varFlag),
            )
        self.conn.commit()

    def listBudgetLines(self) -> list[BudgetLine]:
        rows = self.conn.execute("SELECT * FROM budgetLines ORDER BY accountNo").fetchall()
        return [BudgetLine(**dict(r)) for r in rows]

    def replaceBudgetLines(self, lines: Iterable[BudgetLine]) -> None:
        self.conn.execute("DELETE FROM budgetLines")
        for l in lines:
            self.conn.execute(
                """
                INSERT INTO budgetLines (
                    accountNo, accountName, section, cashSign, baseAmount,
                    jan2026, feb2026, mar2026, apr2026, may2026, jun2026,
                    jul2026, aug2026, sep2026, oct2026, nov2026, dec2026
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """.strip(),
                (
                    l.accountNo,
                    l.accountName,
                    l.section,
                    l.cashSign,
                    float(l.baseAmount) if l.baseAmount is not None else None,
                    float(l.jan2026) if l.jan2026 is not None else None,
                    float(l.feb2026) if l.feb2026 is not None else None,
                    float(l.mar2026) if l.mar2026 is not None else None,
                    float(l.apr2026) if l.apr2026 is not None else None,
                    float(l.may2026) if l.may2026 is not None else None,
                    float(l.jun2026) if l.jun2026 is not None else None,
                    float(l.jul2026) if l.jul2026 is not None else None,
                    float(l.aug2026) if l.aug2026 is not None else None,
                    float(l.sep2026) if l.sep2026 is not None else None,
                    float(l.oct2026) if l.oct2026 is not None else None,
                    float(l.nov2026) if l.nov2026 is not None else None,
                    float(l.dec2026) if l.dec2026 is not None else None,
                ),
            )
        self.conn.commit()

    def listActualLines(self) -> list[ActualLine]:
        rows = self.conn.execute("SELECT * FROM actualLines ORDER BY accountNo").fetchall()
        return [ActualLine(**dict(r)) for r in rows]

    def replaceActualLines(self, lines: Iterable[ActualLine]) -> None:
        self.conn.execute("DELETE FROM actualLines")
        for l in lines:
            self.conn.execute(
                """
                INSERT INTO actualLines (
                    accountNo, accountName, section, cashSign, baselineAmount,
                    jan2026, feb2026, mar2026, apr2026, may2026, jun2026,
                    jul2026, aug2026, sep2026, oct2026, nov2026, dec2026
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """.strip(),
                (
                    l.accountNo,
                    l.accountName,
                    l.section,
                    l.cashSign,
                    float(l.baselineAmount) if l.baselineAmount is not None else None,
                    float(l.jan2026) if l.jan2026 is not None else None,
                    float(l.feb2026) if l.feb2026 is not None else None,
                    float(l.mar2026) if l.mar2026 is not None else None,
                    float(l.apr2026) if l.apr2026 is not None else None,
                    float(l.may2026) if l.may2026 is not None else None,
                    float(l.jun2026) if l.jun2026 is not None else None,
                    float(l.jul2026) if l.jul2026 is not None else None,
                    float(l.aug2026) if l.aug2026 is not None else None,
                    float(l.sep2026) if l.sep2026 is not None else None,
                    float(l.oct2026) if l.oct2026 is not None else None,
                    float(l.nov2026) if l.nov2026 is not None else None,
                    float(l.dec2026) if l.dec2026 is not None else None,
                ),
            )
        self.conn.commit()

    def listAssumptions(self) -> list[Assumption]:
        rows = self.conn.execute("SELECT key, value FROM assumptions ORDER BY key").fetchall()
        return [Assumption(**dict(r)) for r in rows]

    def setAssumption(self, key: str, value: str | None) -> None:
        self.conn.execute(
            "INSERT INTO assumptions(key,value) VALUES(?, ?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, value),
        )
        self.conn.commit()

    def replaceAssumptions(self, assumptions: Iterable[Assumption]) -> None:
        self.conn.execute("DELETE FROM assumptions")
        for a in assumptions:
            self.conn.execute("INSERT INTO assumptions(key,value) VALUES(?, ?)", (a.key, a.value))
        self.conn.commit()

    def listBreakEven(self) -> list[BreakEvenLine]:
        rows = self.conn.execute("SELECT * FROM breakEven ORDER BY salesperson").fetchall()
        return [BreakEvenLine(**dict(r)) for r in rows]

    def replaceBreakEven(self, lines: Iterable[BreakEvenLine]) -> None:
        self.conn.execute("DELETE FROM breakEven")
        for l in lines:
            self.conn.execute(
                """
                INSERT INTO breakEven (
                    salesperson, baseSales, salesAdjPct, salesOverride, scenarioSales,
                    gpPctScenario, commPctScenario, contributionPerSales,
                    allocatedFixed, beSales
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """.strip(),
                (
                    l.salesperson,
                    float(l.baseSales) if l.baseSales is not None else None,
                    l.salesAdjPct,
                    float(l.salesOverride) if l.salesOverride is not None else None,
                    float(l.scenarioSales) if l.scenarioSales is not None else None,
                    l.gpPctScenario,
                    l.commPctScenario,
                    l.contributionPerSales,
                    float(l.allocatedFixed) if l.allocatedFixed is not None else None,
                    float(l.beSales) if l.beSales is not None else None,
                ),
            )
        self.conn.commit()
