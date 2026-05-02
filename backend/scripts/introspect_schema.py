"""DrishtiCore — Phase 2.5A: dump live SQL Server schema for LLM grounding.

Run with:  python -m scripts.introspect_schema

Produces:
  schema_docs/raw_schema.json   — machine-readable
  schema_docs/raw_schema.md     — human-readable starting point for curation
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.core import db_client  # noqa: E402

SCHEMA_DIR = ROOT / "schema_docs"
RAW_JSON = SCHEMA_DIR / "raw_schema.json"
RAW_MD = SCHEMA_DIR / "raw_schema.md"

_DISPATCH_HINTS = ("dispatch", "shipment", "delivery", "order", "branch")


def _format_table_md(table: dict) -> str:
    lines = [f"## [{table['schema']}].[{table['name']}]\n"]
    if table.get("row_count_estimate") is not None:
        lines.append(f"_Approx. rows: {table['row_count_estimate']:,}_\n")
    lines.append("Description: TODO\n")
    lines.append("| Column | Type | Nullable | PK |")
    lines.append("|---|---|---|---|")
    for col in table["columns"]:
        lines.append(
            f"| `{col['name']}` | {col['type']} | {'yes' if col['nullable'] else 'no'} "
            f"| {'✓' if col['is_pk'] else ''} |"
        )
    if table.get("foreign_keys"):
        lines.append("\n**Foreign keys:**")
        for fk in table["foreign_keys"]:
            lines.append(
                f"- `{fk['from_column']}` → `[{fk['to_schema']}].[{fk['to_table']}].{fk['to_column']}`"
            )
    lines.append("\nExample questions: TODO\n")
    lines.append("Joins: TODO\n")
    return "\n".join(lines)


def main() -> int:
    print("DrishtiCore — schema introspection starting...")
    SCHEMA_DIR.mkdir(parents=True, exist_ok=True)

    snapshot = db_client.introspect_schema()
    tables = snapshot["tables"]

    RAW_JSON.write_text(json.dumps(snapshot, indent=2, default=str), encoding="utf-8")

    md_parts = ["# DrishtiCore — Raw Schema Dump\n"]
    md_parts.append(
        "_Auto-generated. Edit a copy at `curated_schema.md` — do not curate this file._\n"
    )
    schemas = sorted({t["schema"] for t in tables})
    md_parts.append(f"_Schemas: {', '.join(schemas)}_\n")
    md_parts.append(f"_Total tables: {len(tables)}_\n")
    for t in tables:
        md_parts.append(_format_table_md(t))
    RAW_MD.write_text("\n".join(md_parts), encoding="utf-8")

    likely = sorted(
        {
            f"[{t['schema']}].[{t['name']}]"
            for t in tables
            if any(h in t["name"].lower() for h in _DISPATCH_HINTS)
        }
    )
    print(
        f"Found {len(tables)} tables across {len(schemas)} schemas. "
        f"Likely dispatch-related tables: {likely if likely else '(none matched)'}"
    )
    print(f"Wrote: {RAW_JSON}")
    print(f"Wrote: {RAW_MD}")
    print(
        "\nNext: open raw_schema.md, review the auto-generated tables, then save your "
        "curated, annotated copy as schema_docs/curated_schema.md."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
