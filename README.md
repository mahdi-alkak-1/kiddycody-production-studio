# KiddyCody Production Studio

A local-first, provider-independent production engine foundation. Phase 1 is
implemented: validated records, SQLite persistence, isolated project workspaces,
offline provider jobs, budget accounting, knowledge provenance and a CLI.

**Every generation is simulated.** Artifacts are labeled JSON placeholders, not
images, videos or audio. No live AI APIs, paid operations, editor or dashboard exist.

## Quick start on Windows

From the repository root, use the existing Python 3.13 virtual environment:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.lock
.\.venv\Scripts\python.exe -m pip install --no-deps --no-build-isolation -e .
.\.venv\Scripts\python.exe -m kiddycody status
.\.venv\Scripts\python.exe -m kiddycody db-init
.\.venv\Scripts\python.exe -m kiddycody project-create "Garden adventure" --budget 5.00
.\.venv\Scripts\python.exe -m kiddycody project-list
.\.venv\Scripts\python.exe -m kiddycody mock-run --name "Offline demo" --budget 5.00
.\.venv\Scripts\python.exe scripts/run_tests.py
```

Use the UUID returned by project creation with `project-show UUID` and `budget UUID`.
`--help` describes commands. Windows Application Control blocks the generated
`kiddycody.exe` launcher on this machine; use the verified `python -m kiddycody`
commands above without changing security settings. `--root PATH` before the command selects a
different project root; default is the current directory.

Mock runs create two scenes and twelve artifacts covering all six modalities.
Each successful attempt records 100,000 simulated micro-units (0.10 currency units).
A run consumes 1.20 simulated units, with zero real charges. Underfunded runs stop
before the next submission and preserve recorded work. Each run creates a new project.

## Configuration and artifacts

Defaults < `config/development.toml` < optional `.env` < process environment.
Copy `.env.example` only when overrides are needed. No credentials are needed.
All runtime data stays inside the Git-ignored `.data/` tree; use subdirectories for
separate local environments. SQLite is `.data/studio.sqlite3` and workspaces are
`.data/workspaces/<project-uuid>/`. Never manually commit these files.

## Documentation and resuming work

- [Current status](docs/STATUS.md): authoritative handoff and stopping point.
- [Agent instructions](AGENTS.md): permanent implementation and safety rules.
- [Architecture](docs/ARCHITECTURE.md) and [decisions](docs/adr/0001-foundation.md).
- [Development](docs/DEVELOPMENT.md) and [testing](docs/TESTING.md).
- [Provider guidelines](docs/PROVIDERS.md) and [security/cost controls](docs/SECURITY_AND_COSTS.md).
- [Roadmap](docs/ROADMAP.md), [Phase 0 report](SETUP_REPORT.md), [Phase 1 report](PHASE_1_REPORT.md).
- [Phase 1.1 report](PHASE_1_1_REPORT.md): private GitHub initialization and verification.

The private GitHub repository is
[mahdi-alkak-1/kiddycody-production-studio](https://github.com/mahdi-alkak-1/kiddycody-production-studio).
Phase 1.1 published the foundation on `main`. Subsequent work uses feature branches,
passing tests before pushes, pull requests and human approval for major merges.
