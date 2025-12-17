from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .casting import as_bool_yes_no, as_decimal, as_float, as_int, as_str, none_if_nan
from .months import MONTHS_2026


class CoreModel(BaseModel):
    model_config = ConfigDict(extra="ignore", validate_assignment=True, populate_by_name=True)


class Employee(CoreModel):
    id: int | None = None

    employeeName: str = Field(alias="Employee Name")
    department: str | None = Field(default=None, alias="Department")
    role: str | None = Field(default=None, alias="Role")
    active: bool | None = Field(default=True, alias="Active?")

    baseWage: Decimal | None = Field(default=None, alias="Base Wage (Nov-2025)")
    baseSales: Decimal | None = Field(default=None, alias="Base Sales (Nov-2025)")
    baseGpPct: float | None = Field(default=None, alias="Base GP% (Nov-2025)")
    baseCommPct: float | None = Field(default=None, alias="Base Comm% (Nov-2025)")

    salesGrowthPct2026: float | None = Field(default=None, alias="2026 Sales Growth %")
    wageGrowthPct2026: float | None = Field(default=None, alias="2026 Wage Growth %")
    gpOverride: float | None = Field(default=None, alias="GP% Override")
    commOverride: float | None = Field(default=None, alias="Comm% Override")
    notes: str | None = Field(default=None, alias="Notes")

    @field_validator("employeeName", mode="before")
    @classmethod
    def _employee_name(cls, v: Any) -> str:
        s = as_str(v)
        if not s:
            raise ValueError("Employee Name is required")
        return s

    @field_validator("department", "role", "notes", mode="before")
    @classmethod
    def _str_optional(cls, v: Any) -> str | None:
        return as_str(v)

    @field_validator("active", mode="before")
    @classmethod
    def _active(cls, v: Any) -> bool | None:
        b = as_bool_yes_no(v)
        if b is None:
            return True
        return b

    @field_validator("baseWage", "baseSales", mode="before")
    @classmethod
    def _money(cls, v: Any) -> Decimal | None:
        return as_decimal(v)

    @field_validator(
        "baseGpPct",
        "baseCommPct",
        "salesGrowthPct2026",
        "wageGrowthPct2026",
        "gpOverride",
        "commOverride",
        mode="before",
    )
    @classmethod
    def _pct(cls, v: Any) -> float | None:
        return as_float(v)


class EmployeeDaily(CoreModel):
    employeeId: int
    day: date
    sales: Decimal | None = None
    cogs: Decimal | None = None

    @field_validator("employeeId", mode="before")
    @classmethod
    def _employee_id(cls, v: Any) -> int:
        i = as_int(v)
        if i is None:
            raise ValueError("employeeId is required")
        return i

    @field_validator("day", mode="before")
    @classmethod
    def _day(cls, v: Any) -> date:
        s = as_str(v)
        if not s:
            raise ValueError("day is required")
        return date.fromisoformat(s)

    @field_validator("sales", "cogs", mode="before")
    @classmethod
    def _money(cls, v: Any) -> Decimal | None:
        return as_decimal(v)


class EmployeeWeeklyWage(CoreModel):
    employeeId: int
    weekStart: date
    wage: Decimal | None = None

    @field_validator("employeeId", mode="before")
    @classmethod
    def _employee_id(cls, v: Any) -> int:
        i = as_int(v)
        if i is None:
            raise ValueError("employeeId is required")
        return i

    @field_validator("weekStart", mode="before")
    @classmethod
    def _week_start(cls, v: Any) -> date:
        s = as_str(v)
        if not s:
            raise ValueError("weekStart is required")
        return date.fromisoformat(s)

    @field_validator("wage", mode="before")
    @classmethod
    def _wage(cls, v: Any) -> Decimal | None:
        return as_decimal(v)


class Account(CoreModel):
    id: int | None = None

    accountNo: int = Field(alias="Account #")
    accountName: str = Field(alias="Account Name")
    section: str | None = Field(default=None, alias="Section")
    cashSign: int | None = Field(default=None, alias="Cash Sign")
    expenseType: Literal["Fixed", "Variable"] | None = Field(default=None, alias="Expense Type")
    varFlag: int | None = Field(default=None, alias="VarFlag (0/1)")

    @field_validator("accountNo", mode="before")
    @classmethod
    def _acct_no(cls, v: Any) -> int:
        i = as_int(v)
        if i is None:
            raise ValueError("Account # is required")
        return i

    @field_validator("accountName", mode="before")
    @classmethod
    def _acct_name(cls, v: Any) -> str:
        s = as_str(v)
        if not s:
            raise ValueError("Account Name is required")
        return s

    @field_validator("section", mode="before")
    @classmethod
    def _section(cls, v: Any) -> str | None:
        return as_str(v)

    @field_validator("cashSign", "varFlag", mode="before")
    @classmethod
    def _ints(cls, v: Any) -> int | None:
        return as_int(v)

    @field_validator("expenseType", mode="before")
    @classmethod
    def _expense_type(cls, v: Any):
        s = as_str(v)
        if not s:
            return None
        s2 = s.capitalize()
        if s2 not in {"Fixed", "Variable"}:
            return None
        return s2


class BudgetLine(CoreModel):
    id: int | None = None

    accountNo: int = Field(alias="Account #")
    accountName: str = Field(alias="Account Name")
    section: str | None = Field(default=None, alias="Section")
    cashSign: int | None = Field(default=None, alias="Cash Sign")

    baseAmount: Decimal | None = Field(default=None, alias="Base (Nov-2025 Budget)")

    jan2026: Decimal | None = Field(default=None, alias="Jan-2026")
    feb2026: Decimal | None = Field(default=None, alias="Feb-2026")
    mar2026: Decimal | None = Field(default=None, alias="Mar-2026")
    apr2026: Decimal | None = Field(default=None, alias="Apr-2026")
    may2026: Decimal | None = Field(default=None, alias="May-2026")
    jun2026: Decimal | None = Field(default=None, alias="Jun-2026")
    jul2026: Decimal | None = Field(default=None, alias="Jul-2026")
    aug2026: Decimal | None = Field(default=None, alias="Aug-2026")
    sep2026: Decimal | None = Field(default=None, alias="Sep-2026")
    oct2026: Decimal | None = Field(default=None, alias="Oct-2026")
    nov2026: Decimal | None = Field(default=None, alias="Nov-2026")
    dec2026: Decimal | None = Field(default=None, alias="Dec-2026")

    @field_validator("accountNo", mode="before")
    @classmethod
    def _acct_no(cls, v: Any) -> int:
        i = as_int(v)
        if i is None:
            raise ValueError("Account # is required")
        return i

    @field_validator("accountName", mode="before")
    @classmethod
    def _acct_name(cls, v: Any) -> str:
        s = as_str(v)
        if not s:
            raise ValueError("Account Name is required")
        return s

    @field_validator("section", mode="before")
    @classmethod
    def _section(cls, v: Any) -> str | None:
        return as_str(v)

    @field_validator("cashSign", mode="before")
    @classmethod
    def _cash_sign(cls, v: Any) -> int | None:
        return as_int(v)

    @field_validator(
        "baseAmount",
        "jan2026",
        "feb2026",
        "mar2026",
        "apr2026",
        "may2026",
        "jun2026",
        "jul2026",
        "aug2026",
        "sep2026",
        "oct2026",
        "nov2026",
        "dec2026",
        mode="before",
    )
    @classmethod
    def _money(cls, v: Any) -> Decimal | None:
        return as_decimal(v)

    def month_map(self) -> dict[str, Decimal]:
        out: dict[str, Decimal] = {}
        for m, v in zip(
            MONTHS_2026,
            [
                self.jan2026,
                self.feb2026,
                self.mar2026,
                self.apr2026,
                self.may2026,
                self.jun2026,
                self.jul2026,
                self.aug2026,
                self.sep2026,
                self.oct2026,
                self.nov2026,
                self.dec2026,
            ],
            strict=True,
        ):
            if v is not None:
                out[m] = v
        return out


class ActualLine(CoreModel):
    id: int | None = None

    accountNo: int = Field(alias="Account #")
    accountName: str = Field(alias="Account Name")
    section: str | None = Field(default=None, alias="Section")
    cashSign: int | None = Field(default=None, alias="Cash Sign")

    baselineAmount: Decimal | None = Field(default=None, alias="Baseline (Nov-2025 Actual)")

    jan2026: Decimal | None = Field(default=None, alias="Jan-2026")
    feb2026: Decimal | None = Field(default=None, alias="Feb-2026")
    mar2026: Decimal | None = Field(default=None, alias="Mar-2026")
    apr2026: Decimal | None = Field(default=None, alias="Apr-2026")
    may2026: Decimal | None = Field(default=None, alias="May-2026")
    jun2026: Decimal | None = Field(default=None, alias="Jun-2026")
    jul2026: Decimal | None = Field(default=None, alias="Jul-2026")
    aug2026: Decimal | None = Field(default=None, alias="Aug-2026")
    sep2026: Decimal | None = Field(default=None, alias="Sep-2026")
    oct2026: Decimal | None = Field(default=None, alias="Oct-2026")
    nov2026: Decimal | None = Field(default=None, alias="Nov-2026")
    dec2026: Decimal | None = Field(default=None, alias="Dec-2026")

    @field_validator("accountNo", mode="before")
    @classmethod
    def _acct_no(cls, v: Any) -> int:
        i = as_int(v)
        if i is None:
            raise ValueError("Account # is required")
        return i

    @field_validator("accountName", mode="before")
    @classmethod
    def _acct_name(cls, v: Any) -> str:
        s = as_str(v)
        if not s:
            raise ValueError("Account Name is required")
        return s

    @field_validator("section", mode="before")
    @classmethod
    def _section(cls, v: Any) -> str | None:
        return as_str(v)

    @field_validator("cashSign", mode="before")
    @classmethod
    def _cash_sign(cls, v: Any) -> int | None:
        return as_int(v)

    @field_validator(
        "baselineAmount",
        "jan2026",
        "feb2026",
        "mar2026",
        "apr2026",
        "may2026",
        "jun2026",
        "jul2026",
        "aug2026",
        "sep2026",
        "oct2026",
        "nov2026",
        "dec2026",
        mode="before",
    )
    @classmethod
    def _money(cls, v: Any) -> Decimal | None:
        return as_decimal(v)


class Assumption(CoreModel):
    key: str
    value: str | None = None

    @field_validator("key", mode="before")
    @classmethod
    def _key(cls, v: Any) -> str:
        s = as_str(v)
        if not s:
            raise ValueError("Assumption key is required")
        return s

    @field_validator("value", mode="before")
    @classmethod
    def _value(cls, v: Any) -> str | None:
        v = none_if_nan(v)
        if v is None:
            return None
        return str(v).strip() or None


class BreakEvenLine(CoreModel):
    id: int | None = None

    salesperson: str = Field(alias="Salesperson")
    baseSales: Decimal | None = Field(default=None, alias="Base Sales (Nov-2025)")
    salesAdjPct: float | None = Field(default=None, alias="Sales Adj %")
    salesOverride: Decimal | None = Field(default=None, alias="Sales Override")
    scenarioSales: Decimal | None = Field(default=None, alias="Scenario Sales")
    gpPctScenario: float | None = Field(default=None, alias="GP% (Scenario)")
    commPctScenario: float | None = Field(default=None, alias="Comm% (Scenario)")
    contributionPerSales: float | None = Field(default=None, alias="Contribution $/Sales")
    allocatedFixed: Decimal | None = Field(default=None, alias="Allocated Fixed")
    beSales: Decimal | None = Field(default=None, alias="BE Sales")

    @field_validator("salesperson", mode="before")
    @classmethod
    def _salesperson(cls, v: Any) -> str:
        s = as_str(v)
        if not s:
            raise ValueError("Salesperson is required")
        return s

    @field_validator("baseSales", "salesOverride", "scenarioSales", "allocatedFixed", "beSales", mode="before")
    @classmethod
    def _money(cls, v: Any) -> Decimal | None:
        return as_decimal(v)

    @field_validator(
        "salesAdjPct",
        "gpPctScenario",
        "commPctScenario",
        "contributionPerSales",
        mode="before",
    )
    @classmethod
    def _floats(cls, v: Any) -> float | None:
        return as_float(v)
