# Development

Read `AGENTS.md` and `docs/STATUS.md` before changing the implementation.
The project targets Windows and Python 3.13; project syntax requires Python >=3.11.
The existing 3.11 installation is a preserved fallback, not the verified app runtime.

## Reproduce the environment

From `C:\Main folder\kiddycody-production-studio`, use the existing `.venv`.
For a fresh checkout without a virtual environment:

```powershell
py -3.13 -m venv .venv
```

Then:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.lock
.\.venv\Scripts\python.exe -m pip install --no-deps --no-build-isolation -e .
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe scripts/run_tests.py
```

Activation is optional. No execution-policy changes are needed. Dependencies come
from the Python package index; normal application operations and tests are offline.
The lock pins transitive runtime/dev dependencies and the build backend. Do not
silently upgrade them; update the lock and test after deliberate changes. No ML
framework, GPU runtime, HTTP SDK, ORM or dashboard dependency is installed.

Windows Application Control blocks the pip-generated `kiddycody.exe` launcher in
the verified environment. The module CLI through `.venv\Scripts\python.exe -m
kiddycody` is tested and works. Leave the OS security policy intact.

If an old terminal cannot find Git, gh or FFmpeg, reopen the terminal or refresh
that process's PATH from persisted machine/user values. Phase 0 tools are installed;
`status` reports availability in its current process, not an installed-software inventory.

## Local configuration

`config/development.toml` defines `[studio]`: `data_dir`, `currency`,
`paid_operations`. `.env.example` documents supported `KIDDYCODY_` environment names.
Precedence is defaults, TOML, `.env`, then process environment. The `.env` parser
supports simple assignments, surrounding quotes and full-line comments; no shell
expansion, multiline values or inline comments. Unknown prefixed keys are errors.
Data paths must resolve beneath the root's ignored `.data` directory.

Do not enable paid operations for this phase. The setting cannot enable a live
adapter; it exists to make future authorization explicit. No API keys are configured.

## Code and Git workflow

Run the CLI from the root or supply `--root`. Test application logic through Studio
and its services; presentation belongs in the CLI or a future frontend. Add ADRs
when changing persistence, provider policy or production data contracts.

Subsequent phases use feature branches from stable `main`, meaningful commits,
automated tests before pushing, pull requests for review and human approval for
major merges. Phase 1.1 created the private repository
`mahdi-alkak-1/kiddycody-production-studio`; `main` tracks `origin/main`.
For authorized remote work, verify `gh api user --jq .login` is `mahdi-alkak-1`
and verify the expected origin and private visibility. Stop on identity/remote
conflicts. Never create under a different owner, force-push or print `gh auth token`.

Before any local commit, inspect `git status`, `git diff --cached --stat` and the
complete staged diff; verify exclusions and check for credentials. Commit only with
the verified repository-local author identity. Phase 1.1 configured the account's
public name and GitHub noreply address from its authenticated ID/login. Do not
change global identity settings or substitute a personal email. If identity no
longer matches the authorized account, stop and resolve the conflict.
