"""DrishtiCore — pick the best chart type given the result shape and an LLM hint."""

import datetime as dt
from numbers import Number
from typing import Any

ChartType = str
_VALID_TYPES = {"bar", "line", "pie", "kpi"}


def _is_number(value: Any) -> bool:
    return isinstance(value, Number) and not isinstance(value, bool)


def _looks_like_date(name: str, value: Any) -> bool:
    n = name.lower()
    if any(token in n for token in ("date", "month", "year", "day", "period", "quarter")):
        return True
    if isinstance(value, str):
        try:
            dt.datetime.fromisoformat(value)
            return True
        except ValueError:
            return False
    return False


def pick_chart(
    data: list[dict[str, Any]],
    llm_suggestion: str | None,
    x_key: str | None,
    y_key: str | None,
) -> tuple[ChartType, str, str]:
    """Return (chart_type, x_key, y_key) — falling back to inference if needed."""
    if not data:
        return ("kpi", x_key or "label", y_key or "value")

    first_row = data[0]
    columns = list(first_row.keys())

    if (
        llm_suggestion in _VALID_TYPES
        and x_key
        and (y_key or llm_suggestion == "kpi")
        and (llm_suggestion == "kpi" or x_key in first_row)
        and (y_key in first_row if y_key else True)
    ):
        return (llm_suggestion, x_key, y_key or columns[0])

    if len(columns) == 1 and len(data) == 1 and _is_number(first_row[columns[0]]):
        return ("kpi", columns[0], columns[0])

    if len(columns) == 2:
        c1, c2 = columns
        v1, v2 = first_row[c1], first_row[c2]
        if _is_number(v2) and _looks_like_date(c1, v1):
            return ("line", c1, c2)
        if _is_number(v1) and _looks_like_date(c2, v2):
            return ("line", c2, c1)
        if _is_number(v2) and isinstance(v1, str):
            return ("bar", c1, c2)
        if _is_number(v1) and isinstance(v2, str):
            return ("bar", c2, c1)
        if _is_number(v2):
            return ("bar", c1, c2)

    string_col = next(
        (c for c in columns if isinstance(first_row[c], str)), columns[0]
    )
    numeric_col = next(
        (c for c in columns if _is_number(first_row[c])),
        columns[1] if len(columns) > 1 else columns[0],
    )
    return ("bar", x_key or string_col, y_key or numeric_col)
