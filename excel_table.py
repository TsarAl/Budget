from __future__ import annotations

from dataclasses import dataclass
from io import BytesIO
from typing import Any

import pandas as pd


@dataclass(frozen=True)
class TableView:
    header_row: int
    df: pd.DataFrame


def _make_unique_columns(cols: list[Any]) -> list[str]:
    seen: dict[str, int] = {}
    out: list[str] = []
    for c in cols:
        name = "" if c is None or (isinstance(c, float) and pd.isna(c)) else str(c).strip()
        if not name:
            name = "Column"
        if name in seen:
            seen[name] += 1
            name2 = f"{name}_{seen[name]}"
        else:
            seen[name] = 0
            name2 = name
        out.append(name2)
    return out


def suggest_header_row(raw: pd.DataFrame, preferred_tokens: list[str] | None = None) -> int:
    preferred_tokens = preferred_tokens or []

    best_row = 0
    best_score = -1

    for i in range(len(raw)):
        row = raw.iloc[i]
        values = [
            v for v in row.tolist() if not (v is None or (isinstance(v, float) and pd.isna(v)))
        ]
        if not values:
            continue

        strings = [str(v).strip() for v in values]
        non_empty = [s for s in strings if s]
        if not non_empty:
            continue

        token_hits = sum(
            1 for t in preferred_tokens if any(t.lower() == s.lower() for s in non_empty)
        )
        score = len(set(non_empty)) + token_hits * 10

        if score > best_score:
            best_score = score
            best_row = i

    return best_row


def table_from_sheet(
    xlsx_bytes: bytes,
    sheet_name: str,
    header_row: int | None = None,
    preferred_tokens: list[str] | None = None,
) -> TableView:
    raw = pd.read_excel(BytesIO(xlsx_bytes), sheet_name=sheet_name, header=None, dtype=object)

    if header_row is None:
        header_row = suggest_header_row(raw, preferred_tokens=preferred_tokens)

    header = raw.iloc[header_row].tolist()
    cols = _make_unique_columns(header)
    df = raw.iloc[header_row + 1 :].copy()
    df.columns = cols

    df = df.dropna(axis=0, how="all").reset_index(drop=True)

    keep_cols: list[str] = []
    for c in df.columns:
        if c.startswith("Unnamed") and df[c].isna().all():
            continue
        if c == "Column" and df[c].isna().all():
            continue
        keep_cols.append(c)
    df = df[keep_cols]

    return TableView(header_row=header_row, df=df)


def write_tables_to_xlsx(tables: dict[str, pd.DataFrame]) -> bytes:
    bio = BytesIO()
    with pd.ExcelWriter(bio, engine="openpyxl") as writer:
        for sheet, df in tables.items():
            df.to_excel(writer, sheet_name=sheet[:31], index=False)
    return bio.getvalue()
