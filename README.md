# DrishtiCore

Modular insight chatbot. Ask questions in English, get charts and a one-line summary backed by safe T-SQL against your existing SQL Server database.

> **Drishti** (दृष्टि) — Sanskrit for *vision* / *insight*. **Core** signals this is the foundational engine; specialized modules plug in on top.

## Architecture

```
┌──────────────┐       POST /ask        ┌──────────────────────────────────┐
│              │ ─────────────────────▶ │  FastAPI                          │
│  React UI    │                        │  ├── IntentRouter                 │
│  (Vite +     │ ◀───────── BotResponse │  │   └── DispatchSQLModule        │
│   Recharts)  │                        │  │       ├── Gemini (T-SQL JSON) │
│              │                        │  │       ├── sqlglot validator   │
└──────────────┘                        │  │       └── chart picker        │
                                        │  └── read-only DB client          │
                                        └──────────────────────────────────┘
                                                          │
                                                          ▼
                                              ┌────────────────────────┐
                                              │  Existing SQL Server   │
                                              │  (login: drishticore_ro│
                                              │   role: db_datareader) │
                                              └────────────────────────┘
```

**Defense in depth:**
1. The LLM only emits text. It never executes SQL.
2. `sqlglot` (dialect=`tsql`) parses the SQL and rejects DDL/DML/EXEC/sp_*/xp_*/multi-statement, forces `TOP (n)`.
3. The DB login itself only has `db_datareader` (Phase 0.5). Even if 1 and 2 missed something, the database refuses.

## Layout

```
DrishtiCore/
├── backend/      FastAPI service — see backend/README.md
└── frontend/     Vite + React UI — see frontend/README.md
```

## Quickstart

```bash
# 1. Phase 0.5 — create read-only SQL login (one-time, in SSMS)
#    See the playbook for the exact T-SQL.

# 2. Backend
cd backend
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                 # fill in real values
python -m scripts.introspect_schema  # then curate schema_docs/curated_schema.md
uvicorn app.main:app --reload --port 8000

# 3. Frontend (in another shell)
cd frontend
npm install
cp .env.example .env
npm run dev
# → http://localhost:5173
```

## Phases status

| Phase | Status |
|---|---|
| 0.5 — SQL Server admin (manual) | **YOU run this** before backend starts |
| 1A — Backend scaffold | ✅ |
| 1B — Frontend scaffold | ✅ |
| 2A — Config + Gemini client | ✅ |
| 2B — Read-only DB client | ✅ |
| 2.5A — Introspection script | ✅ (`python -m scripts.introspect_schema`) |
| 2.5B — Curate `curated_schema.md` (manual) | **YOU do this** — quality gate for the LLM |
| 3 — Intent router | ✅ |
| 4A–D — DispatchSQLModule (prompt + validator + chart picker + handler) | ✅ |
| 5 — `/ask` + `/health` | ✅ |
| 6A — Types / client / hook | ✅ |
| 6B — Chat window | ✅ |
| 7 — ChartRenderer | ✅ |
| 8 — Polish (memory, errors, persistence, a11y, ErrorBoundary) | ✅ |
| 9 — Manual smoke test | **YOU run this** end-to-end after 0.5 + 2.5B |
| 10 — New module template | Documented; trigger when you add the next module |

## Adding a new module

Follow Phase 10 from the playbook. In short: subclass `Module`, implement `can_handle`/`execute`, register in `app/main.py`'s `build_router()`. Never bypass `validate_sql` or `run_select`.

## Security notes

- `/ask` is unauthenticated by default. **Add an API-key middleware before any internet-facing deploy** (Phase 11 territory).
- DB errors are wrapped before being surfaced — table names and SQL fragments stay server-side.
- The Gemini API key lives only in the backend `.env`. The browser never sees it.
- Never use `sa` or any account with write privileges. The Phase 0.5 read-only role is the boundary.
