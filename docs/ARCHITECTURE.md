# Architecture

## Implemented boundaries

This is a modular Python application with a `src` layout. It deliberately uses
cohesive modules instead of many empty packages. A future dashboard can invoke the
same application services without embedding CLI behavior or provider SDKs.

```text
CLI / future dashboard
          |
        Studio ---------------- creative (offline fixture planning)
          |                     quality (file integrity only)
    GenerationService           editing (protocol only)
       |      |      |
    policy  provider  AssetStore --> Workspace --> files
       |      |
 CostController  MockProvider / future adapters
       |             (quotes, submit, poll)
     Database <---- KnowledgeStore
       |
     SQLite
```

| Concern | Module | Implemented behavior |
| --- | --- | --- |
| Data contracts | `domain.py` | 18 versioned entity types, enums, retry policy |
| Configuration | `config.py` | TOML/env loading, typed values, contained data paths |
| Project orchestration | `studio.py` | Creation, persisted stage events, full offline exercise |
| Creative intelligence | `creative.py` | Deterministic sample brief/script/storyboard, no AI |
| Image/video/audio | `generation.py`, `providers.py` | Six modality contracts, mock job lifecycle |
| Provider integration | `providers.py` | Model catalog, capabilities, limitations, quote/submit/poll protocol |
| Asset management | `assets.py`, `workspace.py` | File registration, hashes, UUID isolation, exclusive writes |
| Quality control | `quality.py` | Size/hash integrity checks, persisted reviews |
| Editing | `editing.py` | Typed plan and editor protocol; no implementation |
| Costs | `costs.py` | Estimates, reservations, ledger, grouping and limits |
| Knowledge | `knowledge.py` | Provenance, human approvals, cross-project reuse queries |
| Persistence | `persistence.py` | Typed repository, migration 1, validated relationships |
| Agent reuse | `skills/verify-foundation/SKILL.md` | Repository-local offline verification procedure |

## Data and database

Records have UUID identity, UTC creation/update timestamps, `schema_version=1` and
JSON metadata for limited extensions. Unknown fields and unsupported versions are
rejected. Money is a nonnegative integer in millionths of a currency unit with an
explicit three-letter currency code. No currency conversion is implemented.

SQLite tables: `projects`, `briefs`, `scripts`, `characters`, `environments`,
`scenes`, `storyboards`, `assets`, `providers`, `models`, `requests`, `attempts`,
`results`, `expenses`, `reviews`, `approvals`, `workflow`, `knowledge`.

Each table has `id` (primary key) and a JSON `payload`. Project-owned tables also
have indexed `project_id` with a foreign key to `projects`. JSON keeps the model and
persistence schemas aligned without introducing an ORM. The repository validates
other scalar and list relationships, ownership and model/provider correspondence
inside a transaction. Those relationships are application-enforced, not all SQL
foreign keys; direct SQL writes are unsupported. IDs in general knowledge `related_id`
are optional provenance pointers rather than guaranteed foreign keys.

Unique indexes protect scene sequence per project, asset path per project,
attempt number per request and one expense per attempt. Expenses and human
approvals are append-only. Attempts cannot leave terminal states. Request inputs
and relationships cannot be reassigned. Approved knowledge cannot be rewritten.

Initialization uses an atomic migration under `BEGIN IMMEDIATE` and
`PRAGMA user_version=1`. Newer versions and unversioned databases already containing
tables are rejected. Add numbered transactional migrations for future changes;
back up user databases before migrations. Payload schema migrations must accompany
record changes. There is no destructive reset command.

## Job lifecycle and costs

Validate request and references -> quote -> atomic budget reservation and queued
attempt -> submit with attempt UUID as idempotency key -> persist running/job ID ->
bounded polling -> persist terminal state and expense -> register artifact -> result.
Retries create new attempts and recheck policy; default one attempt, hard cap three.
The built-in mock advances from running to succeeded when polled, or raises a
simulated retryable failure. Job snapshots live in memory; attempts live in SQLite.

Budget reads/reservations use the same `BEGIN IMMEDIATE` transaction so concurrent
callers cannot both spend the same remaining funds. Remaining = budget - recorded
expenses - active reservations. Settlements replace reservation accounting with
actual accounting atomically. Unknown quotes cannot reserve. Unknown final costs or
poll exhaustion retain the reservation. Known overruns are recorded truthfully and
block subsequent work; accounting must not hide an incurred expense.

## Files, failures and future growth

Each UUID workspace has briefs, research, scripts, storyboards, character/environment
references, generated images/videos, voice/music/SFX, editing, exports and logs.
Only relative portable paths are accepted. Traversal, drive paths, UNC paths,
Windows streams/device names and filesystem link escapes are rejected. Writes are
exclusive. Asset metadata stores relative references, MIME type, size and SHA-256.

SQLite and filesystem writes are not one atomic transaction. Failed creation can
leave an orphan directory; failed artifact registration can leave a file or a
settled attempt without an asset. Preserve these for diagnosis; do not erase costs.
Crash recovery/reconciliation and restartable provider jobs are future work.
The current single-machine app is not a hostile multi-user filesystem sandbox.

Split modules into packages as real implementation grows. Add provider adapters
behind the contract, explicit policy/approval controls before enabling live execution,
and an API client boundary before any dashboard. No networking, vector store,
training, cloud deployment or distributed orchestrator is implemented.
