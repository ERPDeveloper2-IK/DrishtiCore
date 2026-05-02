"""DrishtiCore — read-only SQL Server client.

Security boundary: the SQL Server login (drishticore_ro) has only db_datareader.
This module never issues DDL/DML; the validator + the DB role together enforce that.
"""

import datetime as dt
import decimal
import hashlib
import logging
from functools import lru_cache
from typing import Any

import pyodbc
from cachetools import TTLCache
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.config import get_settings

logger = logging.getLogger("drishticore.db")

_SCHEMA_CACHE: TTLCache[str, dict[str, Any]] = TTLCache(maxsize=4, ttl=600)


class DBError(Exception):
    """Friendly database error — does not leak SQL or schema details."""


@lru_cache
def get_engine() -> Engine:
    """Return a cached SQLAlchemy engine for the read-only login."""
    settings = get_settings()
    engine = create_engine(
        settings.database_url,
        pool_size=5,
        max_overflow=2,
        pool_pre_ping=True,
        pool_recycle=1800,
        future=True,
    )
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except (pyodbc.Error, SQLAlchemyError) as exc:
        logger.exception("DrishtiCore could not establish a SQL Server connection")
        raise DBError(f"DrishtiCore could not connect to SQL Server: {exc}") from exc
    logger.info("DrishtiCore: SQL Server connection pool ready")
    return engine


def _coerce_value(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, decimal.Decimal):
        return float(value)
    if isinstance(value, (dt.datetime, dt.date, dt.time)):
        return value.isoformat()
    if isinstance(value, (bytes, bytearray, memoryview)):
        return bytes(value).hex()
    return value


def run_select(sql: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Execute a validated SELECT statement and return rows as dicts.

    Errors are wrapped in DBError with a friendly message so we do not leak
    table names or SQL fragments to API consumers.
    """
    settings = get_settings()
    sql_hash = hashlib.sha256(sql.encode("utf-8")).hexdigest()[:12]
    param_keys = sorted((params or {}).keys())
    logger.info("DrishtiCore SQL execute hash=%s param_keys=%s", sql_hash, param_keys)
    logger.debug("DrishtiCore SQL text (hash=%s): %s", sql_hash, sql)

    try:
        engine = get_engine()
        with engine.connect() as conn:
            result = conn.execute(text(sql), params or {})
            columns = list(result.keys())
            rows: list[dict[str, Any]] = []
            for i, row in enumerate(result):
                if i >= settings.MAX_ROW_LIMIT:
                    break
                rows.append({col: _coerce_value(val) for col, val in zip(columns, row)})
            return rows
    except (pyodbc.Error, SQLAlchemyError) as exc:
        logger.exception("DrishtiCore DB error (hash=%s)", sql_hash)
        raise DBError("DrishtiCore could not execute the query against the database.") from exc


def introspect_schema(allowed_schemas: list[str] | None = None) -> dict[str, Any]:
    """Return a structured snapshot of tables, columns, and FK relationships.

    Cached for 10 minutes via TTLCache.
    """
    cache_key = ",".join(sorted(allowed_schemas)) if allowed_schemas else "__all__"
    if cache_key in _SCHEMA_CACHE:
        return _SCHEMA_CACHE[cache_key]

    engine = get_engine()
    schema_filter_clause = ""
    params: dict[str, Any] = {}
    if allowed_schemas:
        placeholders = ", ".join(f":s{i}" for i in range(len(allowed_schemas)))
        schema_filter_clause = f" AND TABLE_SCHEMA IN ({placeholders})"
        for i, s in enumerate(allowed_schemas):
            params[f"s{i}"] = s

    try:
        with engine.connect() as conn:
            tables_rows = conn.execute(
                text(
                    "SELECT TABLE_SCHEMA, TABLE_NAME "
                    "FROM INFORMATION_SCHEMA.TABLES "
                    "WHERE TABLE_TYPE = 'BASE TABLE'" + schema_filter_clause +
                    " ORDER BY TABLE_SCHEMA, TABLE_NAME"
                ),
                params,
            ).all()

            columns_rows = conn.execute(
                text(
                    "SELECT TABLE_SCHEMA, TABLE_NAME, COLUMN_NAME, DATA_TYPE, IS_NULLABLE, "
                    "ORDINAL_POSITION "
                    "FROM INFORMATION_SCHEMA.COLUMNS "
                    "WHERE 1=1" + schema_filter_clause +
                    " ORDER BY TABLE_SCHEMA, TABLE_NAME, ORDINAL_POSITION"
                ),
                params,
            ).all()

            pk_rows = conn.execute(
                text(
                    "SELECT kcu.TABLE_SCHEMA, kcu.TABLE_NAME, kcu.COLUMN_NAME "
                    "FROM INFORMATION_SCHEMA.TABLE_CONSTRAINTS tc "
                    "JOIN INFORMATION_SCHEMA.KEY_COLUMN_USAGE kcu "
                    "  ON tc.CONSTRAINT_NAME = kcu.CONSTRAINT_NAME "
                    " AND tc.TABLE_SCHEMA = kcu.TABLE_SCHEMA "
                    "WHERE tc.CONSTRAINT_TYPE = 'PRIMARY KEY'"
                )
            ).all()

            fk_rows = conn.execute(
                text(
                    "SELECT "
                    "  rc.CONSTRAINT_NAME, "
                    "  src.TABLE_SCHEMA AS src_schema, src.TABLE_NAME AS src_table, "
                    "  src.COLUMN_NAME AS src_column, "
                    "  tgt.TABLE_SCHEMA AS tgt_schema, tgt.TABLE_NAME AS tgt_table, "
                    "  tgt.COLUMN_NAME AS tgt_column "
                    "FROM INFORMATION_SCHEMA.REFERENTIAL_CONSTRAINTS rc "
                    "JOIN INFORMATION_SCHEMA.KEY_COLUMN_USAGE src "
                    "  ON src.CONSTRAINT_NAME = rc.CONSTRAINT_NAME "
                    "JOIN INFORMATION_SCHEMA.KEY_COLUMN_USAGE tgt "
                    "  ON tgt.CONSTRAINT_NAME = rc.UNIQUE_CONSTRAINT_NAME "
                    " AND tgt.ORDINAL_POSITION = src.ORDINAL_POSITION"
                )
            ).all()

            row_count_rows = []
            try:
                row_count_rows = conn.execute(
                    text(
                        "SELECT s.name AS schema_name, t.name AS table_name, "
                        "       SUM(p.rows) AS row_count "
                        "FROM sys.tables t "
                        "JOIN sys.schemas s ON s.schema_id = t.schema_id "
                        "JOIN sys.partitions p ON p.object_id = t.object_id "
                        "WHERE p.index_id IN (0, 1) "
                        "GROUP BY s.name, t.name"
                    )
                ).all()
            except (pyodbc.Error, SQLAlchemyError):
                logger.warning("DrishtiCore: sys.partitions not accessible — row counts skipped")
    except (pyodbc.Error, SQLAlchemyError) as exc:
        raise DBError("DrishtiCore could not introspect the database schema.") from exc

    pk_set = {(r.TABLE_SCHEMA, r.TABLE_NAME, r.COLUMN_NAME) for r in pk_rows}
    row_count_map = {
        (r.schema_name, r.table_name): int(r.row_count) for r in row_count_rows
    }

    columns_by_table: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for c in columns_rows:
        key = (c.TABLE_SCHEMA, c.TABLE_NAME)
        columns_by_table.setdefault(key, []).append(
            {
                "name": c.COLUMN_NAME,
                "type": c.DATA_TYPE,
                "nullable": c.IS_NULLABLE == "YES",
                "is_pk": (c.TABLE_SCHEMA, c.TABLE_NAME, c.COLUMN_NAME) in pk_set,
            }
        )

    fks_by_table: dict[tuple[str, str], list[dict[str, str]]] = {}
    for f in fk_rows:
        key = (f.src_schema, f.src_table)
        fks_by_table.setdefault(key, []).append(
            {
                "constraint": f.CONSTRAINT_NAME,
                "from_column": f.src_column,
                "to_schema": f.tgt_schema,
                "to_table": f.tgt_table,
                "to_column": f.tgt_column,
            }
        )

    tables: list[dict[str, Any]] = []
    for t in tables_rows:
        key = (t.TABLE_SCHEMA, t.TABLE_NAME)
        tables.append(
            {
                "schema": t.TABLE_SCHEMA,
                "name": t.TABLE_NAME,
                "columns": columns_by_table.get(key, []),
                "foreign_keys": fks_by_table.get(key, []),
                "row_count_estimate": row_count_map.get(key),
            }
        )

    snapshot = {"tables": tables}
    _SCHEMA_CACHE[cache_key] = snapshot
    return snapshot


def ping() -> bool:
    """Cheap connectivity check for /health."""
    try:
        engine = get_engine()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:  # noqa: BLE001
        return False
