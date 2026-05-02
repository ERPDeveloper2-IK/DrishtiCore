# DrishtiCore — Backend

FastAPI service that converts natural-language questions into safe T-SQL, runs them against a **read-only** SQL Server connection, and returns charts + summaries.

## Prerequisites

1. **Python 3.11+**
2. **Microsoft ODBC Driver 18 for SQL Server**
   - Windows: <https://learn.microsoft.com/en-us/sql/connect/odbc/download-odbc-driver-for-sql-server>
   - macOS: `brew tap microsoft/mssql-release && brew install msodbcsql18`
   - Linux (Debian/Ubuntu): follow the instructions in the same Microsoft page above.
3. **A read-only SQL Server login** — created in **Phase 0.5** of the playbook.
4. **A Google Gemini API key** — free tier is fine (<https://aistudio.google.com/>).

## Setup

```bash
cd backend
python -m venv .venv
. .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env     # then fill in the real values
```

Required `.env` keys (see `.env.example`):

| Key | What |
|---|---|
| `GEMINI_API_KEY` | Google Gemini API key |
| `DB_SERVER` | SQL Server host (or `host,port`) |
| `DB_NAME` | Database name |
| `DB_USER` | Read-only login (`drishticore_ro`) |
| `DB_PASSWORD` | Password from Phase 0.5 |
| `DB_DRIVER` | `ODBC Driver 18 for SQL Server` |
| `DB_ENCRYPT` / `DB_TRUST_CERT` | TLS settings |
| `MAX_ROW_LIMIT` | Hard ceiling on result rows |
| `CORS_ORIGINS` | Comma-separated list, e.g. `http://localhost:5173` |

## Phase 2.5 — Document the schema (do this once)

```bash
python -m scripts.introspect_schema
```

This writes `schema_docs/raw_schema.json` and `schema_docs/raw_schema.md`. **Copy the latter to `schema_docs/curated_schema.md` and edit it** — add business descriptions, example questions, and join hints. The LLM reads the curated file, not the raw one. See `schema_docs/README.md` for the full workflow.

## Run

```bash
uvicorn app.main:app --reload --port 8000
```

Smoke check:

```bash
curl http://localhost:8000/health
# {"status":"ok","service":"DrishtiCore","version":"0.1.0","db":"ok","llm":"configured"}

curl -X POST http://localhost:8000/ask \
  -H 'Content-Type: application/json' \
  -d '{"question":"How many dispatches this year?","history":[]}'
```

Sample chart response:

```json
{
  "kind": "chart",
  "message": "Across 5 branches, 12,340 units were dispatched this year.",
  "chartType": "bar",
  "data": [{"Branch":"Mumbai","TotalQty":4200}, ...],
  "xKey": "Branch",
  "yKey": "TotalQty",
  "sql": "SELECT TOP (1000) [Branch], SUM([Qty]) AS TotalQty ..."
}
```

## Tests

```bash
pytest -q
```

Integration tests against a real SQL Server are gated on `RUN_MSSQL_INTEGRATION=1`.

## Adding a new module

See **Phase 10** of the playbook. In short:

1. Create `app/modules/<your_module>/handler.py` subclassing `Module`.
2. Register it in `build_router()` in `app/main.py`.
3. All SQL must go through `validate_sql`. All DB reads must go through `run_select`. Never bypass.

## Security

- The Phase 0.5 read-only DB login is the ultimate boundary. Even if the SQL validator missed something, the database itself rejects writes.
- The validator (`app/modules/dispatch_sql/validator.py`) blocks DDL, DML, EXEC, system procedures, multi-statements, and `SELECT *`, and forces a `TOP (n)` on the outermost SELECT.
- Database errors are wrapped — table names and SQL fragments are not surfaced to API consumers.
- `/ask` is open by default. Add an API-key middleware before any internet-facing deploy.
