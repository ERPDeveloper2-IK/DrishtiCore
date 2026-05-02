"""Tests for the DrishtiCore chart picker."""

from app.core.chart_picker import pick_chart


def test_empty_data_returns_kpi() -> None:
    assert pick_chart([], None, None, None) == ("kpi", "label", "value")


def test_single_kpi_inferred() -> None:
    chart, x, y = pick_chart([{"TotalQty": 1234}], None, None, None)
    assert chart == "kpi"
    assert x == "TotalQty"


def test_string_plus_numeric_is_bar() -> None:
    chart, x, y = pick_chart(
        [{"Branch": "Mumbai", "TotalQty": 100}], None, None, None
    )
    assert chart == "bar"
    assert x == "Branch"
    assert y == "TotalQty"


def test_date_plus_numeric_is_line() -> None:
    chart, x, y = pick_chart(
        [{"DispatchDate": "2026-01-01", "TotalQty": 100}], None, None, None
    )
    assert chart == "line"
    assert x == "DispatchDate"


def test_month_column_inferred_as_line() -> None:
    chart, x, y = pick_chart(
        [{"MonthNumber": 1, "TotalQty": 100}, {"MonthNumber": 2, "TotalQty": 120}],
        None,
        None,
        None,
    )
    assert chart == "line"
    assert x == "MonthNumber"


def test_llm_suggestion_trusted_when_keys_match() -> None:
    chart, x, y = pick_chart(
        [{"Branch": "Mumbai", "TotalQty": 100}], "pie", "Branch", "TotalQty"
    )
    assert chart == "pie"


def test_invalid_llm_suggestion_falls_back() -> None:
    chart, _, _ = pick_chart(
        [{"Branch": "Mumbai", "TotalQty": 100}], "scatter", "Branch", "TotalQty"
    )
    assert chart == "bar"
