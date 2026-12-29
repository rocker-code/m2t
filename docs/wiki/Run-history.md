# Run history

To [wait for a known execution](https://github.com/rocker-code/m2t/wiki/Agents#wait-for-a-known-execution), keep the same ID and await native completion. **Point-in-time diagnosis:** `m2t runs show <id> --json` for an individual integration or GraphQL execution. **Terminal verification:** confirm the original exit and `m2t runs verify <id>`; for unit or exec use the matching private receipt.

- **Standalone integration or GraphQL (`run-*`):** use
  `m2t runs show <id> --json` for a point-in-time check or to confirm the final
  state and original exit code. Use `m2t runs verify <id>` for terminal integrity.
- **Integration batch (`batch-*`, `m2t test --manifest`):** use
  `m2t batches show <id> --json` for a point-in-time check or terminal
  verification. `show` checks the batch record's integrity before returning
  JSON. Confirm the matching `batch_id`, `terminal: true`, `state: "passed"`
  and `exit_code: 0` before reporting success. The `show` process exit code
  describes the lookup, not the batch result. If the lookup fails, the result
  remains unverified. A verified child run does not establish the batch outcome.
- **Unit/exec:** use bounded executor results and
  private execution receipts, not `m2t.run` records.

```sh
m2t test --tag issue=12 --tag workflow_run=wf-example app/code/Vendor/Module/Test/Integration
m2t runs --json --tag issue=12
m2t runs show "$id" --json
m2t runs fingerprint --json
m2t runs fingerprint --run "$id"
m2t runs export "$id" /path/to/new-bundle
m2t runs verify "$id"
m2t runs verify /path/to/new-bundle
```

Replace `$id` with the announced ID. New GraphQL records identify the suite XML in `selection.config` (`phpunit_graphql.xml.dist` by default); `selection.adapter` is null.

## Durable run evidence

Every validated standalone integration or GraphQL invocation announces
`m2t: run <id>` before preparation and keeps private host history in `$XDG_STATE_HOME/m2t/runs` (default
`~/.local/state/m2t/runs`). Output, timings and attributable JUnit are captured
without report flags; explicit `--junit`/`--timings` keep their existing exports.
The functional status, locking, readiness and GraphQL restoration/quarantine
remain authoritative; failed capture cannot be reported as a verified success.
Do not read complete successful logs routinely. On failure, inspect the relevant
log section and widen only as necessary. `runs show/verify/export` retain their
existing v1 schemas and opt-in log export. Data explicitly requested from a
separate command (such as SQL result rows) is not operational output.

Shell timing uses civil time (not monotonic), full nanoseconds explicitly truncated
to milliseconds. Backwards TSV intervals stay signed; unreadable clocks produce
`invalid` and a generic warning. Benchmark validation rejects both; the bounded
result uses `duration unavailable` without changing the functional status. UTC keeps
`.mmmZ`. Run telemetry failures never fabricate publication; queries instead fail
with 1 if their required verification clock is unavailable. Batch evidence is
mandatory: initial failure launches no child; unavailable final evidence yields
69 absent an earlier child error or applicable interruption. Prior evidence is
retained, not newly verified success. No old measurement is automatically certified.

- Correlate with repeatable `--tag workflow_run=wf-example --tag issue=12 --tag stage=apply`.
  Only these keys and bounded safe identifiers are accepted; never pass secrets.
- Query `m2t runs [--json] [--limit N] [--tag issue=12]` or `m2t runs show <id> --json`.
  `m2t.run` schema version 1 reports state, phase, original exit, UTC observation
  time/source, code identity, selection, environment, counts and artifact integrity.
  Ignore additive fields; state/type/meaning changes require a new schema version.
- `preparing`/`running` require the original live CLI plus its lifetime lock.
  `detached` requires the attributed live runner ID/SID/start identity; neither
  state promises PHPUnit itself is still executing. Orphan locks/PID reuse are
  not proof. `incomplete` is non-terminal unknown, re-verifiable later, not success.
  Only witnessed CLI exit yields passed (0), interrupted (130), or failed (other).
  Passing JUnit counts never override a GraphQL restore failure or earlier error.
- `m2t runs fingerprint [--json] [--run <id>]` honors `--worktree`. Identity covers
  staged, tracked and nonignored untracked bytes without writing Git/index, excludes
  exactly the delivered snapshot runtime catalog, but includes templates/config/dump.
  Ignored-but-copied inputs yield unavailable without names/contents. Before/after
  snapshot/execution differences yield ambiguous. A transient A→B→A edit may escape
  detection: use a stable/immutable checkout. Only newly declared exact report outputs
  are excluded; preexisting inputs remain monitored. `--run` replays the recorded
  kind and exclusions; without it, fingerprint uses the integration scope.
- `m2t runs export <id> <new-or-empty-dir>` makes a private portable bundle with
  sanitized local-only paths and relative artifacts. Logs **and JUnit are sensitive,
  unredacted and excluded by default**. Explicit `--include-logs`/`--include-reports`
  warn; review all content, including private metadata, before sharing.
  `m2t runs verify <id|dir>` checks `run.json` first and every included artifact
  against `SHA256SUMS` (0 intact, 1 missing/mismatch); active/incomplete records
  cannot pass completed integrity verification. Checksums do not prove authenticity,
  trusted origin or test sufficiency. No Composer auth values/paths or arbitrary
  secret environment/selection values belong in metadata. Modes: dirs 0700/files 0600.
- `down`, `reset` and ordinary `gc` retain records. Only explicit
  `m2t gc --runs-older-than 30d` prunes old terminal unlocked history, never an active,
  detached or incomplete record. There is no automatic history deletion.

## Private logs: summaries first

**Never start `-f` or `--follow` unless the user explicitly asks you to follow
the execution.** Permission to run tests or implement this feature does not
authorize follow. Never fill a wait with `tail -f`, repeated reads, polling
loops or streaming subprocesses. Wait for completion. Do not routinely open
complete successful logs.

- **Agent after failure:** `m2t logs <id> --tail 30` with the reported ID.
  Inspect only the relevant excerpt. Expand it only for a concrete diagnostic
  need. Protect unredacted output; it may contain secrets or control bytes.
- **Operator in another terminal:** `m2t logs -f`. Only this separate reader
  supports streaming. Ctrl+C stops the reader alone (exit 130).

`m2t logs` reads the last 100 lines locally by default. Without an ID it
selects the latest start in the current or selected worktree across `test`,
`graphql`, `unit` and `exec`. Unassociated history requires an ID. Keep the
producer's exit status: reading a partial log cannot prove a test outcome.
