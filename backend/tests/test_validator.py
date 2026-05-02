"""Tests for the DrishtiCore T-SQL validator."""

import pytest

from app.modules.dispatch_sql.validator import SQLValidationError, validate_sql


def test_valid_select_with_top_passes() -> None:
    cleaned = validate_sql(
        "SELECT TOP (10) [Branch], SUM([Qty]) AS TotalQty "
        "FROM [dbo].[Dispatches] GROUP BY [Branch]",
        max_rows=1000,
    )
    assert "TOP" in cleaned.upper()


def test_valid_select_without_top_gets_top_injected() -> None:
    cleaned = validate_sql(
        "SELECT [Branch], SUM([Qty]) AS TotalQty FROM [dbo].[Dispatches] GROUP BY [Branch]",
        max_rows=500,
    )
    assert "TOP" in cleaned.upper()
    assert "500" in cleaned


@pytest.mark.parametrize(
    "sql",
    [
        "INSERT INTO [dbo].[Dispatches] ([Qty]) VALUES (1)",
        "UPDATE [dbo].[Dispatches] SET [Qty] = 0",
        "DELETE FROM [dbo].[Dispatches]",
        "MERGE INTO [dbo].[Dispatches] AS t USING [src] AS s ON t.id = s.id "
        "WHEN MATCHED THEN UPDATE SET t.Qty = s.Qty;",
        "DROP TABLE [dbo].[Dispatches]",
        "ALTER TABLE [dbo].[Dispatches] ADD col INT",
        "TRUNCATE TABLE [dbo].[Dispatches]",
    ],
)
def test_dml_ddl_rejected(sql: str) -> None:
    with pytest.raises(SQLValidationError):
        validate_sql(sql, max_rows=1000)


def test_multi_statement_rejected() -> None:
    with pytest.raises(SQLValidationError):
        validate_sql("SELECT 1; DROP TABLE [dbo].[Dispatches]", max_rows=1000)


def test_go_separator_rejected() -> None:
    with pytest.raises(SQLValidationError):
        validate_sql("SELECT 1\nGO\nSELECT 2", max_rows=1000)


def test_exec_sp_rejected() -> None:
    with pytest.raises(SQLValidationError):
        validate_sql("EXEC sp_help", max_rows=1000)


def test_xp_cmdshell_rejected() -> None:
    with pytest.raises(SQLValidationError):
        validate_sql("EXEC xp_cmdshell 'dir'", max_rows=1000)


def test_select_star_rejected() -> None:
    with pytest.raises(SQLValidationError):
        validate_sql("SELECT * FROM [dbo].[Dispatches]", max_rows=1000)


def test_openrowset_rejected() -> None:
    with pytest.raises(SQLValidationError):
        validate_sql(
            "SELECT a.x FROM OPENROWSET('Microsoft.ACE.OLEDB.12.0', 'X', 'Y') AS a",
            max_rows=1000,
        )


def test_empty_sql_rejected() -> None:
    with pytest.raises(SQLValidationError):
        validate_sql("", max_rows=1000)


def test_cte_with_select_passes() -> None:
    cleaned = validate_sql(
        "WITH a AS (SELECT [Branch], [Qty] FROM [dbo].[Dispatches]) "
        "SELECT [Branch], SUM([Qty]) AS TotalQty FROM a GROUP BY [Branch]",
        max_rows=100,
    )
    assert "TOP" in cleaned.upper()
