"""DrishtiCore — T-SQL validator.

Defense-in-depth alongside the read-only DB login: parses the LLM-generated
SQL with sqlglot (dialect="tsql"), enforces a single SELECT statement, blocks
any DDL/DML/EXEC/system procedures, rejects SELECT *, and forces a TOP (n)
row limit on the outermost SELECT.
"""

import logging
import re

import sqlglot
from sqlglot import exp

logger = logging.getLogger("drishticore.validator")


class SQLValidationError(Exception):
    """Raised when the generated SQL fails validation."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


# sqlglot rename history:
#   <25.x had AlterTable / TruncateTable
#   25.x  has Alter (generic) / Truncate or just Command for some DDL
# Resolve names lazily and skip ones not present in the installed version.
_FORBIDDEN_NODE_NAMES = (
    "Insert",
    "Update",
    "Delete",
    "Merge",
    "Drop",
    "Alter",
    "AlterTable",
    "AlterColumn",
    "Create",
    "Truncate",
    "TruncateTable",
    "Grant",
    "Revoke",
    "Command",
)
_FORBIDDEN_NODE_TYPES: tuple[type[exp.Expression], ...] = tuple(
    cls
    for cls in (getattr(exp, n, None) for n in _FORBIDDEN_NODE_NAMES)
    if isinstance(cls, type) and issubclass(cls, exp.Expression)
)

_FORBIDDEN_FUNCTION_PATTERNS = (
    re.compile(r"^sp_", re.IGNORECASE),
    re.compile(r"^xp_", re.IGNORECASE),
)
_FORBIDDEN_FUNCTION_NAMES = {
    "openrowset",
    "openquery",
    "opendatasource",
    "exec",
    "execute",
}
_FORBIDDEN_KEYWORDS_RE = re.compile(
    r"\b(BULK\s+INSERT|OPENROWSET|OPENQUERY|OPENDATASOURCE|EXEC(UTE)?\s+sp_|"
    r"EXEC(UTE)?\s+xp_|sp_executesql|xp_cmdshell)\b",
    re.IGNORECASE,
)


def _ensure_no_go_separator(sql: str) -> None:
    # T-SQL "GO" is a batch separator — sqlglot may not always reject it cleanly.
    for line in sql.splitlines():
        if line.strip().upper() == "GO":
            raise SQLValidationError("DrishtiCore rejected SQL: GO separators are not allowed.")


def _ensure_no_forbidden_keywords(sql: str) -> None:
    if _FORBIDDEN_KEYWORDS_RE.search(sql):
        raise SQLValidationError(
            "DrishtiCore rejected SQL: contains a forbidden keyword (EXEC / sp_* / xp_* / OPENROWSET / BULK INSERT)."
        )


def _walk_check_forbidden(tree: exp.Expression) -> None:
    for node in tree.walk():
        # sqlglot >= 25 may yield a tuple (node,) or a node — normalize to node
        if isinstance(node, tuple):
            node = node[0]
        if isinstance(node, _FORBIDDEN_NODE_TYPES):
            raise SQLValidationError(
                f"DrishtiCore rejected SQL: contains forbidden statement '{type(node).__name__}'."
            )
        if isinstance(node, exp.Star):
            raise SQLValidationError(
                "DrishtiCore rejected SQL: SELECT * is not allowed — list columns explicitly."
            )
        if isinstance(node, (exp.Anonymous, exp.Func)):
            name = (getattr(node, "name", "") or "").lower()
            if not name and isinstance(node, exp.Anonymous):
                name = (node.args.get("this") or "").lower() if isinstance(
                    node.args.get("this"), str
                ) else ""
            if name:
                if name in _FORBIDDEN_FUNCTION_NAMES:
                    raise SQLValidationError(
                        f"DrishtiCore rejected SQL: forbidden function call '{name}'."
                    )
                for pat in _FORBIDDEN_FUNCTION_PATTERNS:
                    if pat.match(name):
                        raise SQLValidationError(
                            f"DrishtiCore rejected SQL: forbidden procedure call '{name}'."
                        )


def _is_pure_select(tree: exp.Expression) -> bool:
    if isinstance(tree, exp.Select):
        return True
    if isinstance(tree, exp.Union):
        return _is_pure_select(tree.left) and _is_pure_select(tree.right)
    if isinstance(tree, exp.With):
        # Each CTE expression must itself be a Select (or Union of Selects).
        for cte in tree.expressions:
            inner = cte.this if hasattr(cte, "this") else None
            if inner is None or not _is_pure_select(inner):
                return False
        body = tree.this
        return body is not None and _is_pure_select(body)
    if isinstance(tree, exp.Subquery):
        return _is_pure_select(tree.this)
    return False


def _outer_select(node: exp.Expression) -> exp.Select | None:
    if isinstance(node, exp.Select):
        return node
    if isinstance(node, exp.With) and isinstance(node.this, exp.Select):
        return node.this
    if isinstance(node, exp.Union):
        return _outer_select(node.left)
    return None


def _existing_limit_value(select: exp.Select) -> int | None:
    """Return the integer value of an existing TOP/LIMIT, or None if absent/unreadable."""
    for key in ("limit", "top"):
        node = select.args.get(key)
        if node is None:
            continue
        # The numeric literal may be at .this, .expression.this, or .expression depending
        # on sqlglot version and dialect.
        for attempt in (
            getattr(node, "expression", None),
            getattr(node, "this", None),
            node,
        ):
            if attempt is None:
                continue
            inner = getattr(attempt, "this", attempt)
            try:
                return int(str(inner))
            except (TypeError, ValueError):
                continue
    return None


def _inject_top(tree: exp.Expression, max_rows: int) -> exp.Expression:
    """Force a TOP (max_rows) on the outermost SELECT.

    Strategy: if no TOP/LIMIT is present, add one. If present and <= max_rows
    keep it. If larger, tighten to max_rows.
    """
    select_node = _outer_select(tree)
    if select_node is None:
        raise SQLValidationError(
            "DrishtiCore could not enforce a row limit on the generated SQL."
        )

    current = _existing_limit_value(select_node)
    if current is not None and current <= max_rows:
        return tree

    # Use sqlglot's own .limit() which renders as TOP (n) under the tsql dialect.
    # This avoids version-pinned references to exp.Top / exp.Limit constructors.
    new_select = select_node.limit(max_rows, copy=False)
    if new_select is not select_node:
        # Older sqlglots return a new node; replace into the tree.
        select_node.replace(new_select)
    return tree


def validate_sql(sql: str, max_rows: int) -> str:
    """Validate and normalize a piece of LLM-generated T-SQL.

    Returns the cleaned/limited SQL string ready for execution.
    Raises SQLValidationError on any policy violation.
    """
    if not sql or not sql.strip():
        raise SQLValidationError("DrishtiCore rejected SQL: empty statement.")

    cleaned = sql.strip().rstrip(";").strip()
    _ensure_no_go_separator(cleaned)
    _ensure_no_forbidden_keywords(cleaned)

    try:
        statements = sqlglot.parse(cleaned, read="tsql")
    except sqlglot.errors.ParseError as exc:
        raise SQLValidationError(f"DrishtiCore rejected SQL: parse error ({exc}).") from exc

    statements = [s for s in statements if s is not None]
    if len(statements) != 1:
        raise SQLValidationError(
            "DrishtiCore rejected SQL: only a single statement is allowed."
        )

    tree = statements[0]
    if not _is_pure_select(tree):
        raise SQLValidationError(
            f"DrishtiCore rejected SQL: only SELECT statements are allowed (got '{type(tree).__name__}')."
        )

    _walk_check_forbidden(tree)
    tree = _inject_top(tree, max_rows)

    rendered = tree.sql(dialect="tsql")
    logger.debug("DrishtiCore validator: rendered SQL: %s", rendered)
    return rendered
