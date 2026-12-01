# Testing

```powershell
.\.venv\Scripts\python.exe scripts/run_tests.py
.\.venv\Scripts\python.exe -m pip check
```

The runner creates a fresh `.verification/tests-<random-id>/` with captured output,
JUnit XML and test temp directories. It never reuses a previous run directory.
This avoids pytest replacing prior artifacts via a fixed `--basetemp` path and
keeps all test data inside the project. Extra pytest arguments can follow the script.

Tests cover configuration precedence/invalid values, versioned serialization,
money/time validation, project creation, reopen/migration guards, transaction
rollback, unique relationships, all six provider modalities, job progression,
idempotency, retry limits, duplicate submissions, concurrent budget reservations,
unknown cost handling, actual overruns, disabled paid/live execution, workspace
isolation, traversal/Windows paths, junction escapes, quality checks, knowledge
approval provenance, CLI commands/errors and full end-to-end offline runs.

An autouse fixture denies socket connections in the test process. The CLI subprocess
tests execute only local code. No tests import real AI SDKs or request credentials.
Windows can deny symlink creation; the escape test then uses an ordinary directory
junction inside the isolated test tree. It does not elevate privileges or alter
Windows security settings.

## Manual end-to-end exercise

```powershell
.\.venv\Scripts\python.exe -m kiddycody db-init
.\.venv\Scripts\python.exe -m kiddycody mock-run --name "Foundation verification" --budget 5.00
.\.venv\Scripts\python.exe -m kiddycody project-list
```

Use the returned ID with `project-show ID` and `budget ID`. Expect two scenes,
twelve attempts/results/assets/reviews/expenses, all generation modalities, five
workflow events, 1.20 simulated units spent, 3.80 remaining and no active reservation.
Inspect `exports/mock-manifest.json` and `logs/workflow.json` in its UUID workspace.
Generated JSON artifacts intentionally do not pretend to be playable media.

The preserved `scripts/verify_environment.py` is the Phase 0 local FFmpeg/Git smoke
test. It produces a synthetic clip, not AI production media. It expects tools on
PATH, Python 3.13 and no Git remotes. Phase 1.1 has now configured `origin`, so this
historical smoke script is not an applicable post-publication check unchanged.
Use `scripts/run_tests.py` for current foundation verification. Any future revision
of the Phase 0 script must explicitly account for the authorized remote.
