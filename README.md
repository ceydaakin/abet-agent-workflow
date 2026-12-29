# abet-agent-workflow

AI agent workflow for ABET course performance assessment; synthetic course and outcome data only.

## Scope
Research prototype for a graduation-project idea; no implementation or measured results yet. Keep the repository private. Only use public appropriately licensed or synthetic data; never commit credentials, private data, or inaccessible unpublished materials.

## Planned structure and roadmap
1. `data/` — Define synthetic assessment schema and mappings. Generate two terms/two courses, synthetic IDs, rubrics and grade-to-outcome map; validate schema and versioned manifests; no PII.
2. `src/ingestion/` — Build deterministic outcome calculator. Weighted rubric scores and thresholds; verify against hand-calculated fixtures and missing-grade cases.
3. `src/agents/` — Design planning and tool contracts. Read-only retrieval, cross-term/course comparisons, citations and uncertainty; test malformed and missing inputs.
4. `src/workflows/` — Gate report, email, archive and forms. Draft-only side effects, approval gate and audit record; tests for denied actions; no actual sends.
5. `reports/tests/` — Evaluate and demonstrate workflows. Golden synthetic tasks, numerical exactness, source traceability, failure cases, reproducible commands.

## Reproducibility and completion
Pin dependencies, document datasets and licenses, use fixed seeds and held-out evaluation, add automated tests, and publish honest limitations. Local run commands and results will be added only after implementation.
