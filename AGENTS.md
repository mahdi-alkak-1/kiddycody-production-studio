# KiddyCody Production Studio agent instructions

## Start here

Before changing code, read `SETUP_REPORT.md`, `README.md`, `docs/STATUS.md`,
`docs/ARCHITECTURE.md`, the relevant ADRs and the current implementation/tests.
Inspect Git status and preserve existing user work. Use project documentation as
the persistent handoff; never assume earlier conversations are available.

## Vision

Build a professional, modular, reusable, agent-driven production engine spanning
research, concepts, storytelling, scripts, storyboards, consistent characters and
environments, image/video/audio generation, review, editing and delivery. Improve
quality and cost using accumulated production knowledge. Remain independent of
AI vendors and models. A dashboard is a future client of application services.

## Architecture and conventions

- Python source lives in `src/kiddycody`; use small cohesive modules until actual
  complexity justifies packages. Keep provider SDKs outside domain and orchestration.
- Models in `domain.py` are validated, JSON-serializable and explicitly versioned.
  Use UUID relationships, UTC-aware timestamps and integer currency micro-units.
  Never use floating-point arithmetic for costs. Unknown prices are not zero.
- Route generation through `GenerationService` and `CostController`. Adapters must
  not own authorization or budget policy. Persist attempts before submission.
- Use `Database` for persistence and append-only transactional migrations. Preserve
  old data; refuse unknown newer schemas. No media blobs in SQLite.
- Keep artifacts in `.data/`, scoped by project UUID, through `Workspace` and
  `AssetStore`. Do not derive directory names from user project names. Use exclusive
  writes and validate paths, links and project ownership.
- Keep configuration centralized; `.env.example` contains placeholders only.
  Extend records with deliberate schema changes or JSON metadata, not arbitrary fields.
- Use descriptive snake_case Python names, type annotations, small functions and
  meaningful error messages. Prefer stdlib; justify new dependencies and pin the lock.

## Autonomous implementation

Carry authorized work through implementation, diagnosis, testing and documentation.
Make routine decisions independently. Do not ask for repeated confirmation of
authorized work. Explain significant assumptions in an ADR or phase report.
When blocked, continue independent tasks, preserve successful work and report the
precise blocker. Do not fabricate test results or Git identities. Do not expand phases.

## Tests and documentation

- Run `.venv\Scripts\python.exe scripts/run_tests.py` for changed foundation code.
  Add behavioral tests for new capabilities and regressions, including failure paths.
- All foundation tests and workflows must be offline. No paid or real AI requests.
  Exercise cost limits, concurrent reservations, unknown costs, cross-project
  relations and unsafe paths when touching those boundaries.
- Use isolated test directories inside `.verification`; the runner retains evidence.
  Do not overwrite or recursively remove existing user data as test setup/cleanup.
- Run `pip check` after dependency changes and verify Python 3.13 compatibility.
  Preserve Python 3.11 as fallback; do not alter or uninstall its existing installation.
- Update `docs/STATUS.md` at each phase boundary with exact implemented behavior,
  tests, blockers, decisions and next steps. Keep README examples executable.
  Separate actual features from mock behavior, interfaces and future work.
- Record architectural decisions in `docs/adr/`. Create phase reports with execution
  evidence, limitations, Git state and a clear stopping point.

## Security, privacy and costs

Restrict implementation changes to this project. Never delete pre-existing personal
files, change unrelated projects, uninstall software, disable security controls or
read unrelated credentials. Never print tokens or keys. Do not commit credentials,
`.env`, media, databases, virtual environments, caches or verification artifacts.
Prompts and feedback may contain sensitive data: keep local artifacts private and
avoid copying them into source-controlled reports. Automatic observations are not
human-approved knowledge. Preserve explicit approval provenance and reviewed content.

Paid operations are disabled by default. Phase 1 accepts only the built-in offline
mock provider, even if the paid setting is true. Future live support requires a
separately authorized phase with request-bound human authorization, bounded quotes,
atomic reservations, idempotent submission and actual-cost reconciliation. Never
release an uncertain charge as zero; preserve reservations for reconciliation.
Retry only within policy, and account for each attempt. Mock costs are simulated.

## Git and GitHub

Private repository: `https://github.com/mahdi-alkak-1/kiddycody-production-studio`.
`origin` uses that repository's HTTPS URL; `main` tracks `origin/main`.
Verify CLI identity using `gh api user --jq .login`; never print tokens. The connected
GitHub app can use a different account; do not assume they match.
Keep `main` stable. Use feature branches for subsequent phases, meaningful commits,
automated tests before pushing, and pull requests for review. Run automated tests
before merging too. Major merges require human approval.
Inspect staged names and full diff, check ignores and secrets, then commit only when
tests pass and an existing Git identity is available. Never invent an identity or
change global identity settings. The Phase 1.1 repository-local identity is derived
from the verified account name and its ID-based GitHub noreply email. Remote creation,
publishing and pushing require authorization for the current task. Never change the
repository to public or force-push as part of routine work.

## Phase boundaries and completion

Phase 1 is the repository foundation: models, SQLite, workspaces, mocks, budget
protection, CLI, knowledge and documentation. No live AI, real production jobs,
automated editing beyond interfaces, dashboard, embeddings, training or complex
multi-agent orchestration. Do not begin Phase 2 without a new instruction.
Phase 1.1 initialized the private repository and published the verified foundation;
it did not authorize Phase 2 or live production work.
At completion, report what changed, tests and mock results, security/cost checks,
limitations and Git/commit state. Confirm no personal-file deletion, paid requests
or unauthorized push. Stop at the assigned phase boundary.
