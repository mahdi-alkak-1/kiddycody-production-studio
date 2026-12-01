---
name: verify-foundation
description: Verify KiddyCody Production Studio foundation changes with offline tests and a local mock workflow. Use for this repository's implementation checks and phase handoffs.
---

Read the repository's `AGENTS.md` and `docs/STATUS.md`, inspect changed code and
consult `docs/TESTING.md` for expected behavior. Resolve paths from the repository
root; this skill does not authorize changes outside it or any remote operation.

Use the project interpreter directly: `.venv\Scripts\python.exe`. Run
`scripts/run_tests.py` to retain evidence in a unique ignored `.verification`
directory. Run `-m pip check` after dependency changes. Diagnose failures before
claiming verification; do not repeatedly rerun passing checks without new evidence.

For a full workflow exercise, run `-m kiddycody db-init`, then
`-m kiddycody mock-run --name "Foundation verification" --budget 5.00`. Each run
creates a fresh UUID workspace. Inspect its budget, scenes, attempts, assets,
reviews and workflow manifest; expected counts and amounts are in `docs/TESTING.md`.
Do not substitute a real provider or treat simulated expenses as real charges.

Preserve prior artifacts and reservations. Record pass/fail counts, evidence paths,
mock project ID and limitations in the phase report and update `docs/STATUS.md`.
Inspect staged files/ignores before an authorized local commit. Do not create a
remote, push, invent a Git identity or begin the next phase as part of verification.
