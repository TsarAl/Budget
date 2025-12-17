from __future__ import annotations

from decimal import Decimal
from typing import Any

import math


def none_if_nan(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, float) and math.isnan(value):
        return None
    return value


def as_str(value: Any) -> str | None:
    value = none_if_nan(value)
    if value is None:
        return None
    s = str(value).strip()
    return s or None


def as_int(value: Any) -> int | None:
    value = none_if_nan(value)
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return int(value)
    s = str(value).strip().replace(",", "")
    try:
        return int(float(s))
    except ValueError:
        return None


def as_float(value: Any) -> float | None:
    value = none_if_nan(value)
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return float(int(value))
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip().replace(",", "")
    try:
        return float(s)
    except ValueError:
        return None


def as_decimal(value: Any) -> Decimal | None:
    value = none_if_nan(value)
    if value is None or value == "":
        return None
    if isinstance(value, Decimal):
        return value
    if isinstance(value, bool):
        return Decimal(int(value))
    if isinstance(value, (int, float)):
        return Decimal(str(value))
    s = str(value).strip().replace(",", "")
    try:
        return Decimal(s)
    except Exception:
        return None


def as_bool_yes_no(value: Any) -> bool | None:
    value = none_if_nan(value)
    if value is None or value == "":
        return None
    if isinstance(value, bool):
        return value
    s = str(value).strip().lower()
    if s in {"yes", "y", "true", "1"}:
        return True
    if s in {"no", "n", "false", "0"}:
        return False
    return None
