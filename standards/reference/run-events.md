# Run Event Contract v1

`agent_platform_mcp.events` defines the dataclasses and validators; the store and collectors own collection, SQLite storage,
deduplication, export and retention. Defining an event does not claim it was collected or persisted.

- event_id/run_id are independent UUID4 values. Feature names and retry counters are not run identities.
- parent_run_id is present only for actual child execution, never equal to run_id.
- task_id is the canonical feature name; timestamps must be UTC. schema_version is currently 1.
- project_id may be null for unregistered contexts; backend/model may be null when not reported.
- skill_versions maps observed skill IDs to package SHA256 hashes. Empty means not supplied, not proof of no skill usage.
- collection_source is wrapper/direct/native_import. completeness is full/partial/unavailable.
- Usage preserves provider source and input/output/cache-read/cache-write fields separately. Unknown is null, not zero.
  Do not sum cache and input counts without provider-specific semantics. Actual cost and price snapshots belong to the store.
- ReviewResult has distinct decision_id/review_cycle_id/review_attempt_id, reviewer_id, role, attempt, decision,
  code_fingerprint, run_id and docs-relative artifact. A CLI exit code is not a review decision.
- Deduplicate retransmitted events by event_id and repeated decisions by decision_id. Do not collapse different roles
  that reviewed the same code. Only that role's approved decision resets its consecutive rejected counter.
- Repeated rejections of one role are a human decision; no tool records new decisions or changes run state for them. `usage_report` counts rejection streaks from stored rows only, as a metric. Another role's approval does not settle them.
- Raw prompts, source and tool outputs are not collected by default. Validators check structure, not secret sanitization;
  Collectors must project metadata and mask before storage. No event is stored automatically by this module.

Example: `errors = validate(event)`. An empty error list means structurally valid, not approved, verified, or persisted.

## Direct Session Runs

Role instructions carry only their own `state start <type>/<name> --role <role> …` / `state end` line; the shared rules are here.

- Run `state start` inside the session that does the role work: the run records that session's ID, so the session's
  tokens are attributed to it. Pass `--model <id>` and `--root <root>`.
- `--backend` is detected inside Claude Code and Codex. In a plain terminal pass it; when omitted it is recorded as
  `unknown`. Session tokens are attributed only to claude, codex and unknown runs (Gemini and Copilot have no session
  observation).
- `task_id` is the feature key `<type>/<name>`; a `features/` prefix is dropped, as the gate does. `observe usage --feature`
  groups by this key, so use no other name.
- End with `state end <run-id> completed|failed|interrupted|cancelled`.
- Never keep two runs open in one session: end the previous role's run before starting the next. Overlapping runs make the
  session's usage ambiguous and it is attributed to neither.
- Wrapper runs (`*_run`, `run <role>`) record themselves; do not start a second run for them.
- Report an observation failure and continue the work; a failure to store required verification evidence is not completion.

## SQLite Storage

`tools.store.open()` opens `.local/state.db` (or `AGENT_PLATFORM_STATE_DB`) with
schema version 8, foreign keys, five-second lock timeout and transactional writes.
Migrations 1-8 create, in order, the evidence, checkpoint/control, actions, continuations, feedback and
improvements tables and then the `events_run` index. The evidence, actions, continuations, feedback and
improvements tables are read for existing rows only; nothing writes to them. The separate RunEvent wire
contract remains version 1.
Store objects are context managers. New files use mode 0600. Symlink paths and
unknown future schemas fail closed. Store initialization/I/O errors are reported
as StoreError without raw SQLite diagnostics.

Repeated identical event/decision IDs are no-ops; changed content conflicts.
Run identity cannot change between events. Usage is a snapshot, never an additive
counter; missing fields can be completed but conflicting known counts are refused.
Review attempt collisions cannot overwrite decisions. Role counters follow insertion
order for the same project/task, preserving other roles and code-change history.
Only supported metadata payload keys are accepted; known secret patterns are rejected.
Structural validation cannot guarantee arbitrary caller strings contain no private data.

## Pricing and Retention

Optional manual `.agent-config.json` pricing configuration (illustrative fixture rates,
not actual provider prices):

```json
{"pricing":{"price_id":"my-reviewed-rates","currency":"USD","as_of":"2026-09-14","models":{
  "exact-model-id":{"input_per_mtok":"2","output_per_mtok":"4","cache_read_per_mtok":"0.5",
                    "cache_write_per_mtok":"1","input_includes_cache":true}
}}}
```

Set cache semantics explicitly. Inclusive input subtracts the separately priced
cache fields; cache is never blindly added to total input. All needed counts/rates
must be known for an estimate. Decimal rates and source date/ID/currency/model are
stored in the run-start snapshot; configuration changes cannot rewrite old estimates.
The internal `state_queries.usage_summary(scenario=...)` recalculates a separate scenario; neither the MCP tool nor the CLI exposes it. Mixed
currencies are not summed. Actual reported cost remains null when not collected.

CLI `state usage`, `state export --out new.json`, `state import export.json`, and
`state prune --before <UTC timestamp>` operate on this one SQLite store. Exports
are structured JSON snapshots, not a second JSONL event journal. Imports are
idempotent replay, not an all-or-nothing transaction; retry a stopped import with
the same IDs. Finished unreferenced runs older than the cutoff are pruned; active
runs and review-linked runs/history remain to preserve counters and audit identity.
Default explicit prune cutoff is 180 days; no background deletion occurs.

## Codex Native Usage

The collector reads the `turn.completed` usage object and maps `input_tokens`, `cached_input_tokens`,
`cache_write_input_tokens` and `output_tokens`, without adding cached or reasoning tokens again. Native source identity includes thread ID and
the single observed turn; a repeated source cannot be attributed to another run.
Multiple completed turns, malformed streams, missing thread identity or invalid
counts remain unavailable rather than being guessed or blindly summed. Resume
telemetry needs a separate source-event adapter; this parser handles fresh exec only.


## Trace context

`run_started.payload` may carry `trace_id` (32 hex) and `span_id` (16 hex) parsed from the
`TRACEPARENT` environment variable (W3C trace context, version `00`, non-zero ids). They join a
platform run to the CLI session's OpenTelemetry trace; see `observability-otel.md`. Absent or
malformed values are omitted, never guessed.
