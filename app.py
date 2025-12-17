from __future__ import annotations

from pathlib import Path

import streamlit as st

from core.importer import import_workbook_to_sqlite
from ui_shared import getDbPath, getDefaultDbPath, getDefaultXlsxPath, resetCachedRepos, setDbPath


st.set_page_config(page_title="Budget_v1", layout="wide")

st.title("Budget_v1 — Budget Program")

st.write(
    "This app imports a budget Excel workbook as the starting data basis, then stores edits in a local SQLite database. "
    "Use the pages on the left to manage Employees, Budget, Break-even, and Dashboard charts."
)

with st.sidebar:
    st.header("Project")
    db_path_str = st.text_input("SQLite DB path", value=str(getDbPath()))
    if st.button("Use DB path", width="stretch"):
        setDbPath(Path(db_path_str))
        resetCachedRepos()
        st.success("DB path set.")

    default_xlsx = getDefaultXlsxPath()
    st.caption("Default workbook:")
    st.code(str(default_xlsx) if default_xlsx else "(not set; use Upload)")

st.subheader("Import workbook")

col1, col2 = st.columns([2, 1])
with col1:
    uploaded = st.file_uploader("Upload Excel (.xlsx)", type=["xlsx"])
with col2:
    use_default = st.button("Import default workbook", width="stretch")

db_path = Path(db_path_str) if db_path_str else getDefaultDbPath()

if use_default:
    default_xlsx = getDefaultXlsxPath()
    if default_xlsx is None:
        st.error("Default workbook path is not configured.")
    elif not default_xlsx.exists():
        st.error("Default workbook file not found.")
    else:
        import_workbook_to_sqlite(
            xlsx_bytes=default_xlsx.read_bytes(),
            db_path=db_path,
            source_name=default_xlsx.name,
        )
        setDbPath(db_path)
        resetCachedRepos()
        st.success("Imported default workbook into SQLite.")

if uploaded is not None and st.button("Import uploaded workbook", type="primary"):
    import_workbook_to_sqlite(xlsx_bytes=uploaded.getvalue(), db_path=db_path, source_name=uploaded.name)
    setDbPath(db_path)
    resetCachedRepos()
    st.success("Imported uploaded workbook into SQLite.")

st.info(
    "After import, go to the Employees / Budget / BreakEven / Dashboard pages to edit data and view charts. "
    "All edits are saved in the SQLite DB you selected."
)
