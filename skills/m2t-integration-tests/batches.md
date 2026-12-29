# Integration batches

Replace the example files and batch ID with your own:

```sh
m2t test --manifest /path/to/manifest.json --tag issue=15
m2t batches show batch-20261107T000000Z-1234abcd --json
m2t test --manifest /path/to/manifest.json --resume batch-20261107T000000Z-1234abcd
```

Example manifest:

```json
{
  "schema": "m2t.test-manifest",
  "schema_version": 1,
  "selection": ["tests/*.php"],
  "phpunit": {"filter": "testA|testB", "group": [], "exclude_group": []},
  "groups": [
    {"id": "first", "files": ["tests/A Test.php"]},
    {"id": "second", "files": ["tests/BTest.php"]}
  ]
}
```

The project owns the intended selection; m2t validates its exact ordered file
partition, not risk or full-suite sufficiency. Use the commands and JSON above.
This opt-in interface is integration-only. Required fields: `schema`, integer
`schema_version: 1`, nonempty `selection` and `groups`. Optional `config` is
relative to `dev/tests/integration/` and overrides the initialized project's
`integration.phpunit` (`phpunit.xml.dist` by default). Optional `phpunit` supports only a nonempty `filter` string
and ordered `group`/`exclude_group` arrays of nonempty strings. Group IDs are unique and match
`[a-z][a-z0-9-]{0,63}`; no per-group overrides.

Paths/globs are regular PHP files relative to `magento_root`, sorted bytewise with literal
spaces. No directories, symlinks, traversal, absolute/runtime paths or control
characters. Empty matches, duplicate/overlapping patterns, omissions and extras
fail before any group. Strict JSON is bounded to 8 MiB/depth 32, rejects unknown/
duplicate keys, nulls and wrong types, and is never evaluated. Only `--resume`,
`--no-wait` and existing safe `--tag` options accompany `--manifest`; no positional
selection, report/config overrides or arbitrary PHPUnit arguments.

Sequential groups hold the existing instance lock across gaps and retain normal
preparation, readiness, snapshot, isolation and cleanup. First failure or incomplete
evidence stops later work. Callers get bounded results. Native output stays in private logs. No teardown or reset runs between groups.

## Evidence and results

`${XDG_STATE_HOME:-$HOME/.local/state}/m2t/batches/<id>` (directories 0700,
files 0600) keeps `batch.json`, `selection.json`, `identity.json`, private
manifest, `SHA256SUMS` and `attempts/<n>/groups/<id>/` independently of volumes
and original child records. Child `m2t.run` v1 retains its three artifacts and states.

The ledger uses `schema: m2t.batch`, `schema_version: 1`, `kind: integration`,
`batch_id`, `state`, boolean `terminal`, integer or null `exit_code` and
millisecond UTC `times`. States: `preparing`, `running`, `passed`, `failed`,
`interrupted`, `incomplete`. `verification` records observation time, source
and reason. `selection` records digests and files. `identity` describes
availability, reason and code, configuration and environment identities.
`groups` records ID, files, state, child ID/state/exit (null before start),
attempt, reuse, reason, counts and relative evidence reference.

Check `m2t batches show <id> --json` for the matching `batch_id`, `terminal: true`,
`state: "passed"` and `exit_code: 0`. A successful lookup alone proves no
test outcome. `coverage` separates `selected`, `submitted`, `reported`,
`not_started`, `not_observed`, `unexpected` and boolean `complete`.
 Nullable unknowns are not zero successes. Coverage lists
distinguish selected, receipt-confirmed submitted, JUnit-attributed reported,
not-started, not-observed and unexpected files. One reported case (including a
skip) accounts for a file, not all its methods. Filtered-out files or missing file
metadata are incomplete, never guessed from classes. Skip-only accounting does
not prove executable assertions or consumer-required minimums. Leaf counts are
summed once; partial totals and missing reports remain explicit. Aggregate JUnit
preserves original cases/diagnostics and never invents pending passing cases.

Unknown group `counts` are null. `totals` includes `tests`, `assertions`,
`failures`, `errors`, `skipped` and `partial`. `missing_reports` explains gaps;
`attempts` identifies immutable attempts. Missing or malformed `aggregate.xml`,
DTDs, invalid counters or unsafe paths cannot prove success.

Exit codes: validation 64, worktree 65, busy 73, resume mismatch/unavailable 78.
The first nonzero child exit wins; otherwise cancellation 130, then incomplete 69.
Success (0) requires complete verified groups, stable inputs, all files reported,
zero failures/errors, with skips explicit. A green subset is not a full-suite pass.

## Resume, recovery and retention

Explicit resume verifies all canonical inputs, stable clean/reproducibly-dirty
code, config bytes/options, immutable runner/toolchain/vendor/service identities
and effective settings/defaults. Any mismatch rejects all reuse before execution;
start a fresh non-resume batch. Successful groups contribute once; unfinished work
gets new child IDs in appended immutable attempts. Completed batches are verified
no-ops. Stable source and no unmanaged sandbox mutations are required; transient
reverted edits between captures are not detectable. Abrupt-loss recovery checks
original PID/start identity, lifetime lock and exact child reconciliation; alive
means busy 73 and unverified death blocks 78. Use existing scoped recovery, never
infer completion from timestamps, containers or JUnit.

Batch copies survive teardown and child pruning. There is no implicit batch
cleanup/export: retention is a separate deliberate action on an exact inactive
directory. Manifests/filters, logs and JUnit/aggregate are private, sensitive and
unredacted; inspect before sharing. Never broadly clean the state root.
