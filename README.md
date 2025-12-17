# Budget_v1

Streamlit app that imports a budget Excel workbook into a local SQLite database, then lets you edit data and view charts via Streamlit pages.

Runtime settings live in `config.ini` and can be edited in the app via the **System Configuration** page.

Notes:
- `config.ini` keys are now written in camelCase (for example `dailyCsvPath`, `defaultDbPath`).
- Legacy snake_case keys are still supported for backwards compatibility.

## Run

PowerShell (from this folder):

- Create venv: `py -m venv .venv`
- Install deps: `.venv\Scripts\python.exe -m pip install -r requirements.txt`
- Start app: `.venv\Scripts\python.exe -m streamlit run app.py`
