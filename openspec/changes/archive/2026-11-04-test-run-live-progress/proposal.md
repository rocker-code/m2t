# Proposal

## Why

`m2t test` and `m2t graphql` already stream PHPUnit in the foreground, but a run
spends minutes in silent stages (service health wait, snapshot sync, GraphQL
dump import, baseline restore, HTTP readiness) and PHPUnit's default dot
progress never says which test is running. Issue #11 asks for detailed,
real-time progress by default, in the terminal and in non-TTY GitHub Actions
logs, without changing test selection, provisioning, sandbox lifecycle, exit
codes or the `--junit`/`--timings` reports.

## What Changes

- Both commands announce, before any Docker work, the scope (integration or
  GraphQL), the adapter (GraphQL) and the selection exactly as the user gave it
  (paths and PHPUnit options such as `--filter`). The runner keeps announcing
  the PHPUnit configuration it resolved (`running PHPUnit with <config>`), so
  configuration resolution stays in one place.
- Every applicable long stage prints a start line and exactly one result line
  with its measured duration, always on (no flag), in English, on stderr:
  runner image, vendor cache, instance lock, services, snapshot, and in the
  runner the platform check, database provisioning and install configuration
  (integration) or fingerprint, source dump import, config import/upgrade, DI
  compile, cache/reindex, baseline capture, baseline restore, HTTP readiness
  and post-run hygiene (GraphQL). Stages that do not run are not announced.
- A failed stage is named in its result line (`<stage>: failed after <d>s
  (status N)`), next to the original command diagnostics that are already
  printed; the GraphQL host summary names the actual failed stage, including
  post-test hygiene instead of mislabelling it PHPUnit. An ephemeral
  runner-to-host failure-stage signal distinguishes cleanup status from an
  earlier PHPUnit exit code; unavailable signals get a generic summary.
  Exit codes, `DIRTY` quarantine and the merged #14 readiness diagnostics
  (including redaction and bounded AMQP recovery) are unchanged.
  Empty/skipped-only GraphQL discovery ends the PHPUnit stage as
  failed with the existing status 64, not as succeeded.
- PHPUnit (>= 10) emits one live line per test start and one per outcome on
  stderr, using PHPUnit's own event wording and native test identity, e.g.
  `Test Started (Vendor\Module\Test\FooTest::testBar)` / `Test Failed (...)`,
  through a runner-owned PHPUnit event tracer prologue. PHPUnit's native
  stdout (progress, totals, duration, failure messages, diffs, locations) is
  untouched, so the native summary is preserved; failure messages are not
  duplicated in the live lines. The consumer's PHPUnit XML and tests are never
  modified and no user flag is needed.
- Fail-open: if the prologue cannot activate (payload missing, autoloader
  missing, PHPUnit without the event API, registration error) one
  `m2t: warning:` line is printed and the suite runs exactly as before.
- Documentation (`m2t --help`, README, skill guide) describes the default
  output, its streams and the unchanged report/exit-code contracts.

Non-goals: no change to test selection, configuration precedence, provisioning,
locks, sandbox lifecycle/hygiene rules, JUnit/TSV formats, exit codes or the
consumer's PHPUnit configuration; no new CLI flag or quiet mode; no streaming
of PHPUnit's raw event log or `--debug`/TeamCity/TestDox output; no persistent
run log or run registry (owned by #12); no changes to #14's merged AMQP
readiness/recovery/redaction or #13's merged snapshot/vendor exclusions.

## Capabilities

### New Capabilities
- `test-run-observability`: live selection and stage progress (with durations
  and stage-named failures) and live per-test PHPUnit progress for the
  integration and GraphQL commands, preserving native PHPUnit output, exit
  codes and reports.

### Modified Capabilities
- None. `graphql-functional-execution`, `graphql-functional-sandbox` and
  `test-job-lifecycle` requirements are preserved unchanged; the new
  capability adds observability on top of them.

## Impact

- Host CLI: `skills/m2t-integration-tests/scripts/lib/common.sh` (stage
  helpers, also copied into the runner image), `cmd_test.sh`, `cmd_graphql.sh`
  and `cli.sh` (help). `image.sh`, `vendor.sh`, `lock.sh` and `instance.sh`
  keep their behavior; wrap the existing `m2t_services_ready` call sites,
  not the old `m2t_instance_up` or AMQP retry logic.
- Runner: `runner/bin/m2t-run`, `m2t-install-config` (generated prepend gains a
  guarded loader include), `m2t-graphql`, `m2t-graphql-probe`, a new
  `runner/php/m2t-live-progress.php` installed at `/m2t/lib/` (not `/m2t/etc`,
  which is a tmpfs at runtime), and `runner/Dockerfile`.
- The runner image content changes, so its hash changes; the vendor cache key
  and the GraphQL installation fingerprint include the image ID, so the first
  run after upgrade rebuilds vendor and the GraphQL sandbox once.
- Tests: Bats (`tests/cli/`, `tests/runner/`) with stubbed Docker; a live script
  under `tests/live/` exercising the prologue against a pinned real PHPUnit
  10.5 in the candidate image; real consumer runs for end-to-end no-TTY evidence;
  the opt-in GraphQL consumer example asserts live lines in its log.
- No new runtime dependency, service, credential or network access.
- Implementation sequencing: merged #14 (PR #17, `238ec220`) and #13 are
  incorporated through a non-fast-forward merge into this published issue
  branch (no rebase/force-push). Re-review and strictly validate the resulting
  exact proposal revision before Apply; no implementation is included here.
