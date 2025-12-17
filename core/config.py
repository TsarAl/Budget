from __future__ import annotations

import configparser
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path


@dataclass(frozen=True)
class AppConfig:
    rootDir: Path
    startDate: date
    endOffsetDays: int
    defaultDbPath: Path
    yearMin: int
    yearMax: int
    dailyCsvPath: Path
    weeklyCsvPath: Path
    defaultXlsxPath: Path | None
    autoImportIfExists: bool
    monthlyShowEmptyGrid: bool
    baseReferenceLabel: str


def _resolvePath(rootDir: Path, p: Path) -> Path:
    p2 = p.expanduser()
    if p2.is_absolute():
        return p2
    return (rootDir / p2).resolve()


def _expandDatePlaceholders(s: str, d: date) -> str:
    """Expand simple date placeholders embedded in config path strings.

    Supported placeholders:
      - YYYY-MM-DD (ISO date)
    """

    if not s:
        return s
    return s.replace("YYYY-MM-DD", d.isoformat())


def _parseBool(v: str | None, default: bool) -> bool:
    if v is None:
        return default
    s = v.strip().lower()
    if s in {"1", "true", "yes", "y", "on"}:
        return True
    if s in {"0", "false", "no", "n", "off"}:
        return False
    return default


def _parseInt(v: str | None, default: int) -> int:
    try:
        return int((v or "").strip())
    except Exception:
        return default


def _parseDate(v: str | None) -> date | None:
    s = (v or "").strip()
    if not s:
        return None
    return date.fromisoformat(s)


def _getCfg(p: configparser.ConfigParser, section: str, key: str, *, fallback: str = "") -> str:
    return (p.get(section, key, fallback=fallback) or "").strip()


def _getCfgCompat(
    p: configparser.ConfigParser,
    section: str,
    key: str,
    legacyKey: str,
    *,
    fallback: str = "",
) -> str:
    v = _getCfg(p, section, key, fallback="")
    if v:
        return v
    return _getCfg(p, section, legacyKey, fallback=fallback)


def loadConfig(rootDir: Path) -> AppConfig:
    cfgPath = rootDir / "config.ini"
    p = configparser.ConfigParser()
    p.read(cfgPath, encoding="utf-8")

    today = date.today()
    default_start = date(today.year, 1, 1)

    start_date = _parseDate(_getCfgCompat(p, "data", "startDate", "start_date", fallback="")) or default_start
    end_offset_days = _parseInt(_getCfgCompat(p, "app", "endOffsetDays", "end_offset_days", fallback="1"), default=1)

    report_day = today - timedelta(days=max(0, end_offset_days))

    default_db_raw = _getCfgCompat(p, "app", "defaultDbPath", "default_db_path", fallback="budget_v1.sqlite3")
    default_db_path = _resolvePath(rootDir, Path(default_db_raw or "budget_v1.sqlite3"))

    year_min = _parseInt(_getCfgCompat(p, "ui", "yearMin", "year_min", fallback="2000"), default=2000)
    year_max = _parseInt(_getCfgCompat(p, "ui", "yearMax", "year_max", fallback="2100"), default=2100)

    daily_csv_raw = _getCfgCompat(p, "data", "dailyCsvPath", "daily_csv_path", fallback="data/employee_daily.csv")
    weekly_csv_raw = _getCfgCompat(p, "data", "weeklyCsvPath", "weekly_csv_path", fallback="data/employee_weekly_wages.csv")

    daily_csv_path = _resolvePath(
        rootDir,
        Path(_expandDatePlaceholders(daily_csv_raw, report_day) or "data/employee_daily.csv"),
    )
    weekly_csv_path = _resolvePath(
        rootDir,
        Path(_expandDatePlaceholders(weekly_csv_raw, report_day) or "data/employee_weekly_wages.csv"),
    )

    default_xlsx_raw = _getCfgCompat(p, "data", "defaultXlsxPath", "default_xlsx_path", fallback="")
    default_xlsx_path = _resolvePath(rootDir, Path(default_xlsx_raw)) if default_xlsx_raw else None

    auto_import_if_exists = _parseBool(
        _getCfgCompat(p, "data", "autoImportIfExists", "auto_import_if_exists", fallback="false"),
        default=False,
    )

    monthly_show_empty_grid = _parseBool(
        _getCfgCompat(p, "employees", "monthlyShowEmptyGrid", "monthly_show_empty_grid", fallback="false"),
        default=False,
    )

    base_reference_label = (
        _getCfgCompat(p, "employees", "baseReferenceLabel", "base_reference_label", fallback="")
    ) or "Nov-2025"

    return AppConfig(
        rootDir=rootDir,
        startDate=start_date,
        endOffsetDays=end_offset_days,
        defaultDbPath=default_db_path,
        yearMin=year_min,
        yearMax=year_max,
        dailyCsvPath=daily_csv_path,
        weeklyCsvPath=weekly_csv_path,
        defaultXlsxPath=default_xlsx_path,
        autoImportIfExists=auto_import_if_exists,
        monthlyShowEmptyGrid=monthly_show_empty_grid,
        baseReferenceLabel=base_reference_label,
    )


def saveConfigValue(rootDir: Path, section: str, key: str, value: str) -> None:
    """Persist a single config value into config.ini."""
    cfg_path = rootDir / "config.ini"
    p = configparser.ConfigParser()
    p.read(cfg_path, encoding="utf-8")
    if not p.has_section(section):
        p.add_section(section)
    p.set(section, key, value)
    with cfg_path.open("w", encoding="utf-8") as f:
        p.write(f)


def saveConfigBool(rootDir: Path, section: str, key: str, value: bool) -> None:
    saveConfigValue(rootDir, section, key, "true" if value else "false")


def saveConfigInt(rootDir: Path, section: str, key: str, value: int) -> None:
    saveConfigValue(rootDir, section, key, str(int(value)))


# Backwards-compatible function names (to be removed after full refactor)
load_config = loadConfig
save_config_value = saveConfigValue
save_config_bool = saveConfigBool
save_config_int = saveConfigInt
