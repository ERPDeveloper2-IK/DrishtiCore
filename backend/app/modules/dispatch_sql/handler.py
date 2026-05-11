"""DrishtiCore — Dispatch SQL module.

Pipeline: question -> Gemini (T-SQL JSON) -> sqlglot validator -> read-only DB
-> chart_picker -> ChartResponse / TextResponse.
"""

from __future__ import annotations

import datetime as dt
import logging
import string
from typing import Any

from app.config import get_settings
from app.core.chart_picker import pick_chart
from app.core.db_client import DBError, run_select
from app.core.llm_client import GeminiClient, LLMError
from app.modules.base import Module
from app.modules.dispatch_sql.prompts import (
    build_sql_prompt,
    filter_relevant_sections,
    load_curated_schema,
)
from app.modules.dispatch_sql.validator import SQLValidationError, validate_sql
from app.schemas.api import BotResponse, ChartResponse, ChatTurn, TextResponse

logger = logging.getLogger("drishticore.modules.dispatch_sql")


_KEYWORDS = (
    # dispatch domain
    "dispatch",
    "dispatches",
    "shipment",
    "shipments",
    "delivery",
    "deliveries",
    "branch",
    "branches",
    "customer",
    "customers",
    "order",
    "orders",
    # enquiry / sales pipeline domain
    "enquiry",
    "enquiries",
    "inquiry",
    "inquiries",
    "lead",
    "leads",
    "follow-up",
    "follow up",
    "followup",
    "quotation",
    "quote",
    "won",
    "lost",
    "conversion",
    "pipeline",
    "marketing executive",
    "mkt exec",
    "stage",
    "c1",
    "c2",
    "c3",
    "c4",
    "overdue",
    "pending",
    "genset",
    # generic time / aggregation triggers
    "this year",
    "last year",
    "last month",
    "this month",
    "last quarter",
    "fiscal year",
    "by month",
    "by branch",
    "by customer",
    "by city",
    "by stage",
    "trend",
    "total",
    "totals",
    "count of",
    "how many",
    "show me",
    "top ",
)


class _SafeDict(dict):
    def __missing__(self, key: str) -> str:  # leave unknown placeholders intact
        return "{" + key + "}"


class DispatchSQLModule(Module):
    name = "dispatch_sql"

    def __init__(self, llm: GeminiClient | None = None) -> None:
        self._llm = llm or GeminiClient()

    async def can_handle(self, question: str, history: list[ChatTurn]) -> float:
        # TODO: replace with an LLM-based classifier once we have multiple modules.
        q = question.lower()
        if any(k in q for k in _KEYWORDS):
            return 0.85
        return 0.4

    async def execute(self, question: str, history: list[ChatTurn]) -> BotResponse:
        settings = get_settings()
        try:
            full_schema = load_curated_schema()
        except FileNotFoundError as exc:
            logger.error("DrishtiCore: curated schema missing: %s", exc)
            return TextResponse(
                message=(
                    "Sorry — DrishtiCore has not been configured with a schema yet. "
                    "An administrator needs to populate schema_docs/curated_schema.md."
                )
            )

        schema = filter_relevant_sections(full_schema, question)
        today_iso = dt.date.today().isoformat()
        prompt = build_sql_prompt(question, schema, history, today_iso)

        try:
            payload = await self._llm.generate_json(prompt)
        except LLMError as exc:
            logger.warning("DrishtiCore: LLM error: %s", exc)
            return TextResponse(
                message="Sorry — DrishtiCore could not generate a query for that question."
            )

        sql = (payload.get("sql") or "").strip()
        chart_hint = payload.get("chart_type")
        x_key = payload.get("x_key")
        y_key = payload.get("y_key")
        summary_template = payload.get("summary_template") or "Here are the results."

        if not sql:
            return TextResponse(
                message="Sorry — DrishtiCore did not produce a SQL query for that question."
            )

        try:
            cleaned_sql = validate_sql(sql, settings.MAX_ROW_LIMIT)
        except SQLValidationError as exc:
            logger.warning("DrishtiCore: SQL rejected: %s", exc.reason)
            return TextResponse(
                message=f"Sorry — DrishtiCore could not run that query safely: {exc.reason}"
            )

        try:
            rows = run_select(cleaned_sql)
        except DBError as exc:
            logger.warning("DrishtiCore: DB error: %s", exc)
            return TextResponse(
                message="Sorry — DrishtiCore could not retrieve data for that question."
            )

        chart_type, final_x, final_y = pick_chart(rows, chart_hint, x_key, y_key)
        summary = self._format_summary(summary_template, rows, final_x, final_y)

        return ChartResponse(
            message=summary,
            chartType=chart_type,
            data=rows,
            xKey=final_x,
            yKey=final_y,
            sql=cleaned_sql,
        )

    @staticmethod
    def _format_summary(
        template: str,
        rows: list[dict[str, Any]],
        x_key: str,
        y_key: str,
    ) -> str:
        if not rows:
            return "No results found."

        total: float = 0.0
        for r in rows:
            v = r.get(y_key)
            if isinstance(v, (int, float)):
                total += float(v)

        distinct_x = {r.get(x_key) for r in rows if r.get(x_key) is not None}

        try:
            total_str = f"{int(total):,}" if total.is_integer() else f"{total:,.2f}"
        except (AttributeError, ValueError):
            total_str = str(total)

        values = _SafeDict(
            total=total_str,
            count=len(rows),
            branches=len(distinct_x),
            categories=len(distinct_x),
        )
        formatter = string.Formatter()
        try:
            return formatter.vformat(template, (), values)
        except (KeyError, IndexError, ValueError) as exc:
            logger.warning("DrishtiCore: summary template format failure: %s", exc)
            return template
