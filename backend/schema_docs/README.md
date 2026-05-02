# DrishtiCore — Schema Documentation

This folder is the LLM's source of truth about your database. **The quality of files here directly determines the quality of generated SQL.**

## Files

- `raw_schema.json` — auto-generated machine-readable snapshot. Regenerate any time.
- `raw_schema.md` — auto-generated Markdown view. **Don't curate this file** — it gets overwritten.
- `curated_schema.md` — **the file fed to the LLM**. Hand-written / hand-edited by a human who understands the business. Required before `/ask` will work.

## Workflow

1. Run `python -m scripts.introspect_schema` from the `backend/` directory. This produces `raw_schema.json` and `raw_schema.md`.
2. Copy `raw_schema.md` → `curated_schema.md`.
3. Open `curated_schema.md` and for every dispatch-relevant table:
   - Replace `Description: TODO` with one sentence describing the business meaning of the table.
   - For each important column add a short note (status code meanings, foreign key semantics, date semantics — e.g. "DispatchDate = the date goods left the warehouse, NOT the order date").
   - Replace `Example questions: TODO` with 2–3 natural-language questions a user might ask that hit this table.
   - Replace `Joins: TODO` with how this table connects to others.
4. Delete tables that are not relevant to the chatbot (audit logs, staging tables, system tables). Smaller curated schema = faster LLM, better SQL.

## Tip

If you want a head-start on the curation, paste the generated `raw_schema.md` to Claude with:

> Based on the table and column names, draft a curated_schema.md where you:
> 1. Group tables by business domain.
> 2. Propose a 1-sentence description and column descriptions, marking guesses with `[GUESS]`.
> 3. Suggest 3–5 example questions per dispatch-related table.
> 4. Identify likely foreign keys and joins.
>
> Do not invent columns or tables. Mark unknowns with `[UNKNOWN]`.

Then verify every `[GUESS]` and `[UNKNOWN]` against the real database before declaring `curated_schema.md` final.
