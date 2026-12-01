# ADR 0001: Local modular foundation

Date: 2026-12-01. Status: accepted for Phase 1.

## Context and decisions

The studio needs stable production records and cost boundaries before live AI or
editing. Use Python 3.13 as the verified runtime; retain existing Python 3.11 as a
fallback. Use Pydantic for validation/JSON schemas rather than implementing extensive
custom validation. Use stdlib argparse, sqlite3, pathlib, tomllib, uuid and decimal.
Pytest is the only direct test dependency. Setuptools builds the src-layout package.

Keep responsibilities in small modules, not empty provider/agent packages. One
modality-aware protocol covers six operations without six identical interfaces.
Provider/model UUIDs remain separate from application workflow logic. Adapters
report capabilities and prices; the application reserves budgets and records costs.

Store typed JSON payloads with relational project keys and uniqueness indexes in
SQLite. This balances validated data evolution with low dependency cost. Enforce
non-project relationships in the repository; an ORM and a normalized column for
every field are deferred until query needs warrant them. Document this tradeoff.

Represent currency in integer micro-units. Reserve before every attempt, serialize
reservation checks in SQLite and never treat unknown prices as zero. Accept only the
exact built-in mock implementation in Phase 1; a self-declared `is_mock` flag is
insufficient. Retain the paid setting as a future control, with no live execution path.

Persist observations separately from explicit human approval. Approval does not
change provenance. Keep approved content immutable; revisions are new observations.
No embeddings, model training or automatic promotion to trusted knowledge.

## Consequences

The foundation remains small, testable and vendor-independent. Runtime needs one
direct third-party dependency. JSON payloads require application relationship
validation; direct SQL edits are unsupported. SQLite serializes writers, appropriate
for this local phase. Files/database lack distributed atomicity. Restartable jobs,
financial reconciliation, live authorization and creative QC remain future work.

Exact dependencies are pinned in `requirements-dev.lock`; it is a version lock,
not a hash-verified supply-chain lock. Python 3.11 was preserved and version-checked,
but this phase's application test evidence is for 3.13 only.
