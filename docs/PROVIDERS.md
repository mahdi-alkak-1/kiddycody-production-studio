# Provider integration guidelines

## Available now

`Provider` is a Python protocol with an `AIProvider` descriptor, an `AIModel`
descriptor, `estimate(request)`, `submit(request, idempotency_key=...)` and
`poll(job_id)`. Models advertise modalities, capabilities and limitations. Requests
carry a model/provider ID, project/scene IDs, prompt, JSON parameters, reference
asset IDs and currency. Job snapshots carry status, optional bytes and actual cost.

The only executable adapter is `MockProvider`, supporting text, image, video,
voice, music and sound effects. Its artifacts are JSON. It quotes 100,000 simulated
micro-units and completes on the second poll. `simulate_failure` exercises retryable
failures. Its job dictionary is in-memory; recorded database attempts survive exit.

Call `GenerationService.run`, not an adapter from CLI or workflow code. The service
rejects other provider classes before any provider method runs. A descriptor's
`is_mock=True` is not sufficient authorization. Default retry count is one; maximum
three. Repeated request IDs cannot create parallel or duplicate completed jobs.

## Required before future live support (not implemented)

1. Obtain explicit authorization for a new phase and the particular paid operation.
   Do not interpret a global enabled flag or a creative approval as spending authority.
2. Add trusted adapter registration, request-bound human approval with a maximum
   spend/currency/expiry and single-use or idempotent consumption in the reservation
   transaction. Only the central gateway may issue execution authorization.
3. Validate model capabilities, parameter limits, reference ownership and media
   requirements. Bind the price quote to the complete request and a quote expiry.
   Unknown prices must fail closed; reserve an authorized upper bound for variable costs.
4. Submit with an idempotency key and persist external job IDs. Design recovery for
   timeouts after successful remote submission; never blindly repeat an uncertain call.
5. Bound polling/backoff/retries, classify sanitized errors, support cancellation
   and durable restart/resume. Retain reservations for unknown states or charges.
6. Reconcile actual expenses for success, failure and cancellation. Record overruns
   honestly, alert/block further work and never silently discard incurred charges.
7. Stream large downloads to validated project paths, hash/register media and validate
   MIME/format. The current bytes snapshot is for small mock fixtures, not large videos.
8. Add offline adapter contract tests and fault/reconciliation tests before any
   separately approved live smoke test. Keep secrets out of logs and serialized records.

Potential providers/models include Higgsfield, Seedance, Veo, Kling, OpenAI and
Gemini TTS. These are roadmap candidates only; no SDK, endpoint or capability claim
for them is implemented or verified in this phase.
