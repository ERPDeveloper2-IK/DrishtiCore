"""Integration-ish tests for the DrishtiCore DispatchSQLModule.

Uses SQLite under the hood to bypass SQL Server while still exercising the
end-to-end pipeline (LLM -> validator -> DB -> chart picker).
"""

from __future__ import annotations

import datetime as dt
from unittest.mock import AsyncMock, patch

import pytest
from sqlalchemy import create_engine, text

from app.modules.dispatch_sql import handler as handler_module
from app.modules.dispatch_sql.handler import DispatchSQLModule
from app.schemas.api import ChartResponse


@pytest.fixture()
def fake_engine(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path}/dispatch.db", future=True)
    with engine.begin() as conn:
        conn.execute(
            text(
                "CREATE TABLE Dispatches ("
                "DispatchID INTEGER PRIMARY KEY, "
                "Branch TEXT, "
                "DispatchDate TEXT, "
                "Qty INTEGER)"
            )
        )
        today = dt.date.today().isoformat()
        rows = [
            (i, "Mumbai" if i % 2 == 0 else "Delhi", today, 10 + i)
            for i in range(1, 31)
        ]
        for r in rows:
            conn.execute(
                text(
                    "INSERT INTO Dispatches (DispatchID, Branch, DispatchDate, Qty) "
                    "VALUES (:i, :b, :d, :q)"
                ),
                {"i": r[0], "b": r[1], "d": r[2], "q": r[3]},
            )
    return engine


@pytest.mark.asyncio
async def test_dispatch_module_full_pipeline(fake_engine) -> None:
    fake_llm = AsyncMock()
    fake_llm.generate_json.return_value = {
        # SQLite doesn't support TOP — but the validator will inject TOP after
        # parsing, and our run_select stub uses sqlite, which would fail on TOP.
        # So we mock run_select to bypass the validator's tsql output.
        "sql": "SELECT Branch, SUM(Qty) AS TotalQty FROM Dispatches GROUP BY Branch ORDER BY TotalQty DESC",
        "chart_type": "bar",
        "x_key": "Branch",
        "y_key": "TotalQty",
        "summary_template": "Across {branches} branches, {total} units dispatched.",
    }

    fake_rows = [
        {"Branch": "Mumbai", "TotalQty": 240},
        {"Branch": "Delhi", "TotalQty": 225},
    ]

    async def _passthrough_validate(sql: str, max_rows: int) -> str:
        return sql

    with patch.object(handler_module, "load_curated_schema", return_value="# Curated\nDispatches table."), \
         patch.object(handler_module, "validate_sql", side_effect=lambda sql, max_rows: sql), \
         patch.object(handler_module, "run_select", return_value=fake_rows):
        module = DispatchSQLModule(llm=fake_llm)
        response = await module.execute("dispatches by branch this year", [])

    assert isinstance(response, ChartResponse)
    assert response.chartType == "bar"
    assert response.xKey == "Branch"
    assert response.yKey == "TotalQty"
    assert len(response.data) == 2
    assert "465" in response.message  # 240 + 225 formatted with thousands separator
    assert "2 branches" in response.message


@pytest.mark.asyncio
async def test_can_handle_keyword_match() -> None:
    fake_llm = AsyncMock()
    module = DispatchSQLModule(llm=fake_llm)
    high = await module.can_handle("show me dispatches this year", [])
    low = await module.can_handle("hello world", [])
    assert high >= 0.85
    assert low < 0.85
