"""DrishtiCore — LLM prompt templates for the Dispatch SQL module."""

from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path

from app.schemas.api import ChatTurn

logger = logging.getLogger("drishticore.modules.dispatch_sql.prompts")

_SCHEMA_DOC = Path(__file__).resolve().parents[3] / "schema_docs" / "curated_schema.md"


@lru_cache
def load_curated_schema() -> str:
    """Read schema_docs/curated_schema.md from disk (cached)."""
    if not _SCHEMA_DOC.exists():
        raise FileNotFoundError(
            "DrishtiCore is missing schema_docs/curated_schema.md — "
            "complete Phase 2.5 before running."
        )
    return _SCHEMA_DOC.read_text(encoding="utf-8")


def filter_relevant_sections(schema_md: str, question: str, max_chars: int = 8000) -> str:
    """Return the entire schema if small enough, else only sections matching question keywords.

    TODO: replace with embeddings-based retrieval once the schema grows large.
    """
    if len(schema_md) <= max_chars:
        return schema_md

    keywords = {
        w.lower().strip(",.?!:;")
        for w in question.split()
        if len(w) > 3
    }

    sections: list[str] = []
    current: list[str] = []
    for line in schema_md.splitlines():
        if line.startswith("# ") or line.startswith("## "):
            if current:
                sections.append("\n".join(current))
            current = [line]
        else:
            current.append(line)
    if current:
        sections.append("\n".join(current))

    selected = [s for s in sections if any(k in s.lower() for k in keywords)]
    if not selected:
        return schema_md[:max_chars]

    out = "\n\n".join(selected)
    if len(out) > max_chars:
        out = out[:max_chars]
    return out


_SYSTEM_HEADER = """You are the SQL generator for DrishtiCore, an insight chatbot.
You generate Microsoft SQL Server T-SQL. Not PostgreSQL, not MySQL, not standard SQL.

Hard rules — these are non-negotiable:
- Use `SELECT TOP (n)` for row limits, never `LIMIT`.
- Use `YEAR(col)`, `MONTH(col)`, `DATEPART(quarter, col)` for date math.
- Use `GETDATE()` for the current timestamp.
- Always use two-part naming: `[schema].[table]`.
- Quote identifiers with square brackets when they contain spaces or reserved words.
- Never use `SELECT *`. List every column explicitly.
- Aggregates must have aliases, e.g. `SUM(Qty) AS TotalQty`.
- For "this year": `WHERE YEAR([DateColumn]) = YEAR(GETDATE())`.
- For "this month": `WHERE YEAR([DateColumn]) = YEAR(GETDATE()) AND MONTH([DateColumn]) = MONTH(GETDATE())`.
- For "last N days": `WHERE [DateColumn] >= DATEADD(day, -N, GETDATE())`.

Forbidden — never emit any of these:
- INSERT, UPDATE, DELETE, MERGE, TRUNCATE, DROP, ALTER, CREATE
- EXEC, EXECUTE, sp_*, xp_*
- OPENROWSET, OPENQUERY, OPENDATASOURCE, BULK INSERT

You MUST return only a single JSON object — no commentary, no markdown fences:
{
  "sql": "<single SELECT statement, T-SQL>",
  "chart_type": "bar" | "line" | "pie" | "kpi",
  "x_key": "<column or alias used as x-axis/category>",
  "y_key": "<column or alias used as y-axis/value>",
  "summary_template": "<one-sentence summary, with placeholders like {total}>"
}
"""

_FEW_SHOT_EXAMPLES = """Examples:

User: dispatches this year by branch
{
  "sql": "SELECT TOP (1000) [Branch], SUM([Qty]) AS TotalQty FROM [dbo].[Dispatches] WHERE YEAR([DispatchDate]) = YEAR(GETDATE()) GROUP BY [Branch] ORDER BY TotalQty DESC",
  "chart_type": "bar",
  "x_key": "Branch",
  "y_key": "TotalQty",
  "summary_template": "Across {branches} branches, {total} units were dispatched this year."
}

User: monthly dispatch trend in 2026
{
  "sql": "SELECT MONTH([DispatchDate]) AS MonthNumber, SUM([Qty]) AS TotalQty FROM [dbo].[Dispatches] WHERE YEAR([DispatchDate]) = 2026 GROUP BY MONTH([DispatchDate]) ORDER BY MonthNumber",
  "chart_type": "line",
  "x_key": "MonthNumber",
  "y_key": "TotalQty",
  "summary_template": "Total dispatches across {count} months in 2026: {total}."
}

User: total dispatches this year
{
  "sql": "SELECT SUM([Qty]) AS TotalQty FROM [dbo].[Dispatches] WHERE YEAR([DispatchDate]) = YEAR(GETDATE())",
  "chart_type": "kpi",
  "x_key": "TotalQty",
  "y_key": "TotalQty",
  "summary_template": "{total} units dispatched so far this year."
}
"""


def _format_history(history: list[ChatTurn]) -> str:
    if not history:
        return "(no prior turns)"
    last = history[-4:]
    lines = [f"{t.role.upper()}: {t.content}" for t in last]
    return "\n".join(lines)


def build_sql_prompt(
    question: str,
    schema_md: str,
    history: list[ChatTurn],
    today_iso: str,
) -> str:
    """Assemble the full prompt sent to Gemini."""
    schema_block = "```markdown\n" + schema_md.strip() + "\n```"
    history_block = _format_history(history)
    return (
        f"{_SYSTEM_HEADER}\n"
        f"Today's date: {today_iso}\n\n"
        f"Database schema for DrishtiCore (curated):\n{schema_block}\n\n"
        f"Recent conversation:\n{history_block}\n\n"
        f"{_FEW_SHOT_EXAMPLES}\n"
        f"User: {question}\n"
        f"Respond with the JSON object only."
    )
