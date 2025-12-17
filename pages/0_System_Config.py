from __future__ import annotations

import streamlit as st

from ui_shared import getConfigRawValue, getAppConfig, setConfigBool, setConfigInt, setConfigValue


st.set_page_config(page_title="System Config", layout="wide")

st.title("System Configuration")

cfg = getAppConfig()


def _getRawCompat(section: str, key: str, legacyKey: str, *, fallback: str) -> str:
    v = getConfigRawValue(section, key, fallback="")
    if v:
        return v
    return getConfigRawValue(section, legacyKey, fallback=fallback)

st.caption("Edits are saved to config.ini.")

with st.form("system_config"):
    st.subheader("App")
    default_db_path = st.text_input("Default SQLite DB path", value=str(cfg.defaultDbPath))
    end_offset_days = st.number_input(
        "End offset days (tables end at today - offset)",
        min_value=0,
        value=int(cfg.endOffsetDays),
        step=1,
    )

    st.subheader("UI")
    year_min = st.number_input("Employees year min", min_value=1900, value=int(cfg.yearMin), step=1)
    year_max = st.number_input("Employees year max", min_value=1900, value=int(cfg.yearMax), step=1)

    st.subheader("Data")
    daily_csv_path = st.text_input(
        "Daily employee CSV path",
        value=_getRawCompat("data", "dailyCsvPath", "daily_csv_path", fallback=str(cfg.dailyCsvPath)),
    )
    weekly_csv_path = st.text_input(
        "Weekly wages CSV path",
        value=_getRawCompat("data", "weeklyCsvPath", "weekly_csv_path", fallback=str(cfg.weeklyCsvPath)),
    )
    default_xlsx_path = st.text_input(
        "Default workbook path (optional)",
        value=str(cfg.defaultXlsxPath) if cfg.defaultXlsxPath else "",
    )
    auto_import_if_exists = st.checkbox("Auto import if CSV exists", value=bool(cfg.autoImportIfExists))
    start_date = st.text_input(
        "Start date (optional, YYYY-MM-DD)",
        value=cfg.startDate.isoformat() if cfg.startDate else "",
    )

    st.subheader("Employees")
    monthly_show_empty_grid = st.checkbox("Monthly show empty grid", value=bool(cfg.monthlyShowEmptyGrid))
    base_reference_label = st.text_input("Base reference label", value=str(cfg.baseReferenceLabel))

    submitted = st.form_submit_button("Save", type="primary")

if submitted:
    setConfigValue("app", "defaultDbPath", default_db_path.strip())
    setConfigInt("app", "endOffsetDays", int(end_offset_days))

    setConfigInt("ui", "yearMin", int(year_min))
    setConfigInt("ui", "yearMax", int(year_max))

    setConfigValue("data", "dailyCsvPath", daily_csv_path.strip())
    setConfigValue("data", "weeklyCsvPath", weekly_csv_path.strip())
    setConfigValue("data", "defaultXlsxPath", default_xlsx_path.strip())
    setConfigBool("data", "autoImportIfExists", bool(auto_import_if_exists))
    setConfigValue("data", "startDate", start_date.strip())

    setConfigBool("employees", "monthlyShowEmptyGrid", bool(monthly_show_empty_grid))
    setConfigValue("employees", "baseReferenceLabel", base_reference_label.strip())

    st.success("Saved config.ini")
