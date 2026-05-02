# DrishtiCore — Tests

Two tiers:

- **Unit tests** (`tests/`) — pure Python, no external services. Run anywhere with `pytest`.
- **Integration tests** (`tests/integration/`) — hit a real SQL Server. Skipped by default; opt in with `RUN_MSSQL_INTEGRATION=1`.

## Run unit tests

```bash
cd backend
pytest -q
```

## Run integration tests

```bash
RUN_MSSQL_INTEGRATION=1 pytest tests/integration -q
```

You will need a `.env` configured with read-only SQL Server credentials (Phase 0.5).
