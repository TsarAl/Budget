from __future__ import annotations

import configparser
from dataclasses import dataclass
from pathlib import Path

import streamlit as st

from core.config import AppConfig, loadConfig, saveConfigBool, saveConfigInt, saveConfigValue
from core.db import connect, migrate
from core.repository import Repos


FALLBACK_DB_PATH = Path(__file__).resolve().parent / "budget_v1.sqlite3"


def setDbPath(dbPath: Path) -> None:
    st.session_state["db_path"] = str(dbPath)


def getDbPath() -> Path:
    p = st.session_state.get("db_path")
    if not p:
        cfg = getAppConfig()
        setDbPath(cfg.defaultDbPath if cfg and cfg.defaultDbPath else FALLBACK_DB_PATH)
        p = str(getAppConfig().defaultDbPath if getAppConfig().defaultDbPath else FALLBACK_DB_PATH)
    return Path(p)


def getDefaultDbPath() -> Path:
    cfg = getAppConfig()
    return cfg.defaultDbPath if cfg and cfg.defaultDbPath else FALLBACK_DB_PATH


@st.cache_resource
def _reposForPath(db_path_str: str) -> Repos:
    db_path = Path(db_path_str)
    conn = connect(db_path)
    migrate(conn)
    return Repos(conn)


def getRepos() -> Repos:
    return _reposForPath(str(getDbPath()))


def resetCachedRepos() -> None:
    _reposForPath.clear()


@st.cache_resource
def getAppConfig() -> AppConfig:
    rootDir = Path(__file__).resolve().parent
    return loadConfig(rootDir)


def resetCachedConfig() -> None:
    getAppConfig.clear()


def setConfigBool(section: str, key: str, value: bool) -> None:
    rootDir = Path(__file__).resolve().parent
    saveConfigBool(rootDir, section, key, value)
    resetCachedConfig()


def setConfigValue(section: str, key: str, value: str) -> None:
    rootDir = Path(__file__).resolve().parent
    saveConfigValue(rootDir, section, key, value)
    resetCachedConfig()


def setConfigInt(section: str, key: str, value: int) -> None:
    rootDir = Path(__file__).resolve().parent
    saveConfigInt(rootDir, section, key, value)
    resetCachedConfig()


def getDefaultXlsxPath() -> Path | None:
    """Return the configured default workbook path (if any)."""
    cfg = getAppConfig()
    return cfg.defaultXlsxPath


def getConfigRawValue(section: str, key: str, *, fallback: str = "") -> str:
    """Return a raw (unresolved) config string value from config.ini."""

    rootDir = Path(__file__).resolve().parent
    cfgPath = rootDir / "config.ini"
    p = configparser.ConfigParser()
    p.read(cfgPath, encoding="utf-8")
    return (p.get(section, key, fallback=fallback) or "").strip()


# Backwards-compatible function names (to be removed after full refactor)
get_app_config = getAppConfig
get_repos = getRepos
get_db_path = getDbPath
get_default_db_path = getDefaultDbPath
reset_cached_repos = resetCachedRepos
reset_cached_config = resetCachedConfig
set_config_bool = setConfigBool
set_config_value = setConfigValue
set_config_int = setConfigInt
get_default_xlsx_path = getDefaultXlsxPath
get_config_raw_value = getConfigRawValue
set_db_path = setDbPath
