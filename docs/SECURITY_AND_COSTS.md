# Security and cost controls

## Enforced in Phase 1

- No real AI client or network request path. Only the exact built-in MockProvider
  executes through the generation service. Paid operations default to false; setting
  true still cannot enable a live provider.
- Quotes must be known nonnegative integer micro-units. Request and project currency
  must match. Atomic SQLite reservations precede submissions and every retry.
- Budgets include settled costs and active reservations. Concurrent reservations
  cannot both allocate the same remaining funds. Duplicate completed requests and
  duplicate expense settlements are rejected. Actual provider/model costs are grouped.
- Unknown final costs and unfinished jobs retain reservations. Actual overruns are
  recorded even if they exceed budget, then prevent additional work. Known built-in
  mock failures record simulated zero costs; this rule must not be copied to live APIs.
- UUID workspace isolation, portable relative paths, symlink/junction rejection,
  cross-project relationship checks, exclusive file writes and file-integrity hashes.
- Git ignores local environments, `.env`, `.data`, SQLite files, media, cache files,
  setup logs, verification artifacts and key-file extensions. Configured runtime
  data must remain in `.data`. Example configuration contains no real credentials.
- Human approvals are append-only, reference existing local targets and identify a
  reviewer. Approved knowledge is immutable and retains its original source.

## Trust boundaries and limitations

This is a local application for a trusted operator. Python code, local SQL access
and filesystem permissions are not sandboxed. The repository layer is internal;
direct SQL edits and bypassing services are unsupported. Concurrent hostile
filesystem mutation (TOCTOU attacks) is not hardened. Keep workspace permissions
limited to the operator. Local database/media are not encrypted by the application.

Human reviewer names are explicit local attestations, not authenticated identities.
There is no multi-user authentication, signed approval, remote spending authorization
or live-provider executor. `HumanApproval(purpose="paid_operation")` is a data
contract only and cannot enable spending. Implement authenticated, request-bound
authorization before live providers; see `PROVIDERS.md`.

Observations, prompts, scripts and feedback may contain private material. Keep them
in ignored data, avoid pasting them into committed reports, and share only with
explicit permission. The Phase 1 fixtures contain invented, non-personal content.
Do not print tokens while diagnosing GitHub; use the username-only API query.

No filesystem/database transaction spans artifact writes and SQLite commits. Preserve
partial work and uncertain reservations for manual investigation. Automatic recovery,
refunds, multi-currency accounting and real billing reconciliation are future work.
