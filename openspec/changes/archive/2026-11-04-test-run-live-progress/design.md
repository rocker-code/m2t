# Design

## Context

See proposal.md for motivation and specs/test-run-observability/spec.md for
the behavior contract. Planning baseline: `238ec220` (merged #14 and #13),
integrated without rewriting the already published #11 commits:

- Host CLI (`cmd_test.sh`, `cmd_graphql.sh`) runs every stage in the
  foreground under `set -euo pipefail` and forwards runner stdout/stderr via
  `docker compose exec -T`. `m2t_log`/`m2t_warn`/`m2t_error` already write
  `m2t:`-prefixed English lines to stderr; stdout is PHPUnit's.
- `m2t_timing_start`/`m2t_timing_record` (common.sh, also copied into the image
  at `/m2t/lib/common.sh`) mark the same stage boundaries but are no-ops unless
  `--timings` sets `M2T_TIMING_FILE`. GraphQL measures prerequisites and lock
  wait by hand before the TSV exists.
- Some stages already log a line (vendor build, lock wait, image build/pull,
  probe success, GraphQL state and reuse/invalidation decisions); the merged
  `m2t_services_ready` now times readiness, bounds one AMQP recovery and emits
  redacted cause, failed-service diagnostics and recovery actions on failure.
  The integration CLI records a `services` TSV row and returns the original
  status; GraphQL does likewise, saving `failed_services` to choose later
  redacted log excerpts. Neither command emits a stage start/result pair yet.
  Integration runner now writes `/m2t/out/phase` (`preparation` before the
  `setsid` re-exec, `phpunit` before invoking PHPUnit), and the host clears
  stale `/m2t/out/phase`, JUnit and runner timings before invoking it. Preserve
  these markers and cleanup and the host's existing phase failure summary.
  Snapshot failures now identify scope/path and return 78; vendor input
  failures return 70, under the merged #13 source-copy exclusions. The
  remaining silent stages include snapshot, dump import, upgrade, DI compile,
  reindex, baseline capture and restore, which have no start/end pair or
  always-on duration.
- Integration PHPUnit runs as `php -d auto_prepend_file=/m2t/etc/prepend.php
  vendor/bin/phpunit -c <config>`; the prepend is generated per run by
  `m2t-install-config`. GraphQL runs `php -d memory_limit=4G vendor/bin/phpunit
  -c phpunit-rancho-graphql.xml.dist --log-junit ...` with no prepend.
- `/m2t/etc` and `/m2t/out` are tmpfs mounts in both Compose projects, so any
  file baked into the image there is hidden at runtime; `/m2t/bin` and
  `/m2t/lib` are image paths.
- The consumer (Magento 2.4.8) runs PHPUnit 10.5. PHPUnit's
  `--debug` replaces the default progress and result printers, TeamCity
  output inlines failure messages, and `--log-events-text` prints assertion
  values, telemetry and full event payloads; none satisfies the spec.

## Goals / Non-Goals

**Goals:**
- One small stage-progress API used identically by host and runner scripts.
- Per-test live lines with zero consumer configuration and fail-open loading.
- Unchanged stdout, exit codes, JUnit and TSV.

**Non-Goals:**
- Refactoring stage functions (`m2t_instance_up`, `m2t_ensure_vendor`, ...)
  beyond wrapping their call sites.
- Changing `--timings` phase names, nesting or accounting.
- A quiet/verbose flag, colors, spinners or TTY detection.

## Decisions

### D1. Stage helpers in common.sh, independent of timings

Add to `common.sh`:

- `m2t_stage_start <label>`: prints `m2t: <label>: started`, stores the label
  in `M2T_STAGE`, the start time (`date +%s%3N`) in `M2T_STAGE_STARTED` and
  the owning shell's `BASHPID`. An inherited stage in a subshell belongs to
  its parent and MUST NOT be ended or printed by the child.
- `m2t_stage_end [status]`: prints `m2t: <label>: done in <s.d>s` for status 0
  or `m2t: <label>: failed after <s.d>s (status <N>)` otherwise, then clears
  the active stage and restores any outer stage. Always returns 0 and is a
  no-op when no stage is active. Preserve outer timing when `baseline restore`
  nests inside `data hygiene`.
- `m2t_die` prints its existing `m2t: error:` line, then, when `M2T_STAGE` is
  set, failure lines for every active stage (innermost first) with the exit
  code, then exits with the same
  code. This covers stages that end through `m2t_die` (for example runner
  `m2t_die` calls) without wrapping those commands in conditionals, so
  errexit semantics and statuses are unchanged. Host readiness calls
  `m2t_services_ready` and handles its returned status; `m2t_instance_up`
  exits only inside that helper's subshell and MUST NOT emit a second stage
  result there.
- An exit finalizer closes any still-active stage with the original nonzero
  exit status (including bare command failures under `set -e`, interruption
  and explicit `exit`). Chain it with the existing host `m2t_main` EXIT
  cleanup and GraphQL runner `run.sid` cleanup; do not replace either trap.
  Explicitly end handled failures in GraphQL's conditional branches and clear
  the active stage so the finalizer cannot print twice. It closes nested
  stages innermost first, is silent if none are active and never changes the
  exit status. Do not wrap functions
  relying on `errexit` in `if`/`||` merely to capture their status: Bash
  suppresses errexit inside those functions.

Durations use one decimal of seconds. The helpers use their own variables and
never touch `M2T_TIMING_STARTED` or `M2T_TIMING_FILE`, so the TSV is
byte-compatible. For both host commands, start `services` immediately before
the existing `m2t_services_ready` call and end it only after that helper
returns, keeping its one-attempt AMQP recovery, status, diagnostic ordering,
lock and TSV recording untouched. Its internal `(m2t_instance_up)` subshell
must not print or close its parent's active stage (`BASHPID` owner check): the
first failed attempt that recovers is not a failed services result. On final
failure emit exactly one
stage failure result in addition to #14's existing redacted diagnostics and
host phase summary; do not mask or duplicate healthcheck/log values.

Alternative rejected: printing from `m2t_timing_record` (it is a no-op without
`--timings`, and making it always measure would couple the always-on log to
the opt-in report and its nesting rules).

### D2. Stage labels and placement

Labels are human-readable English, not TSV keys. Host (both commands, call
sites only): `runner image`, `vendor cache`, `instance lock`, `services`,
`snapshot sync`; GraphQL adds `preparation` (wrapping `m2t-graphql prepare`),
`HTTP readiness` (HTTP `up --wait` plus `m2t-graphql-probe`) and the host
`PHPUnit` stage is the runner's. Runner, integration (`m2t-run`):
`platform check`, `database provisioning`, `install configuration`, `PHPUnit`
(start line keeps today's `running PHPUnit with <config>` text, followed by
the result line). Runner, GraphQL (`m2t-graphql`): `installation fingerprint`,
`source dump import`, `config import and upgrade`, `DI compile`,
`cache flush and reindex`, `baseline capture`, `baseline restore` (inside
`restore()`, so it appears both during preparation recovery and after tests),
  `PHPUnit`, `data hygiene`. The existing decision lines (`installation
  invalidated ...`, `reusing installation ...`, `GraphQL state: ...`,
  `GraphQL endpoint ready after N attempt(s)`) are kept. Integration runner's
  existing `/m2t/out/phase` remains `preparation` during the platform,
  database and install-configuration stage lines, then `phpunit`; retain
  `cmd_test.sh`'s current parent summary on failure and its pre-run stale
  report/marker cleanup. Do not replace the phase marker with stage labels.
  `data hygiene`
  reports cleanup's own result, not a pre-existing PHPUnit failure: a failing
  PHPUnit followed by successful restore ends hygiene as `done`, while the
  process still exits with PHPUnit's original status. A cleanup failure shows
  its own failure status even when an earlier PHPUnit failure takes precedence
  for the final process status. Close a failed nested restore explicitly in
  conditional recovery flows before closing hygiene. Close the runner's
  `PHPUnit` stage only after the JUnit nonempty-discovery guard: an otherwise
  successful PHPUnit process with zero non-skipped tests produces `PHPUnit:
  failed ... (status 64)` and retains the existing final status 64. Hygiene
  still runs afterward exactly as today; never report PHPUnit success before
  the discovery guard finishes.

The prerequisites check stays unannounced (sub-second, no user wait).
Integration host `runner image` and `vendor cache` precede its lock; GraphQL
takes the lock before image/vendor and stops HTTP before readiness. Neither
order may change. A snapshot-stage failure retains #13's scope/path
diagnostic and status 78 and cannot start the runner; #14's integration
pre-run report invalidation and early-failure behavior remain unchanged.
Host `preparation` brackets runner lines in separate processes; the stage
stack only handles in-process nesting such as hygiene and restore.

### D3. Selection line on the host

After all argument validation and before `m2t_require_docker`:

- `m2t: integration tests | selection: <args>`
- `m2t: GraphQL tests (adapter rancho, config <config>) | selection: <args>`

`<args>` is the normalized argument list, each element rendered with
`printf %q` only when it contains characters that need quoting, joined by
spaces. `<config>` is `--config` or the adapter default
`phpunit-rancho-graphql.xml.dist`. Integration does not resolve its
configuration on the host: `m2t_select_config` in the runner stays the only
resolver and keeps logging it, avoiding a duplicated precedence rule
(the earlier draft's host-side mirror is dropped).

### D4. Per-test progress through a PHPUnit event tracer prologue

A self-contained PHP file `runner/php/m2t-live-progress.php` is installed at
`/m2t/lib/m2t-live-progress.php`. When loaded as an `auto_prepend_file` it:

1. Activates only in the main PHPUnit process: the script is the PHPUnit
   binary (`basename($_SERVER['argv'][0]) === 'phpunit'`). Any other PHP
   process, including PHPUnit's separate-process children, is a silent no-op.
   This matters because PHPUnit treats any stderr output of an isolated child
   as a test error, and children never receive the parent's events anyway.
2. Requires the project autoloader at `dirname(argv[0]) . '/../autoload.php'`
   (Composer's `vendor/bin` to `vendor/autoload.php`; Composer's loader is
   idempotent, so PHPUnit's own later require is harmless).
3. Checks the PHPUnit 10+ event API exists (`PHPUnit\Event\Facade` and
   `PHPUnit\Event\Tracer\Tracer`) and registers one tracer for
   `Test\PreparationStarted`, `Test\Passed`,
   `Test\Failed`, `Test\Errored`, `Test\Skipped`, `Test\MarkedIncomplete`,
   `Test\ConsideredRisky` and `Test\PreparationFailed` (where present).
   Registration before PHPUnit seals the facade is supported: events queue in
   PHPUnit's deferring dispatcher until the runner starts. The tracer ignores
   all other events without serializing or reading their data; one atomic
   registration avoids a partially installed subscriber set on failure.
4. Writes with `fwrite(STDERR, ...)` (unbuffered in the PHP CLI) exactly:
   `Test Started (<id>)`, `Test Passed (<id>)`, `Test Failed (<id>)`,
   `Test Errored (<id>)`, `Test Skipped (<id>)`, `Test Marked Incomplete
   (<id>)`, `Test Considered Risky (<id>)`, `Test Preparation Failed (<id>)`,
   where `<id>` is `$event->test()->id()` (PHPUnit's native identity, as in its
   summary and JUnit, including `#<data set>`). It never reads messages,
   throwables, values or telemetry from the event.
5. Any missing piece or `Throwable` during 2-3 prints one line
   `m2t: warning: per-test progress disabled (<reason>)` and returns; nothing
   is thrown or registered partially. The tracer's `trace()` body also
   swallows its own errors so it can never alter a test result.

Wiring, guarded at the call site so a missing payload never makes PHP fail at
startup:

- Integration: `m2t-install-config` appends to the generated
  `/m2t/etc/prepend.php`, after the existing `TESTS_INSTALL_CONFIG_FILE`
  definition, `if (is_readable('/m2t/lib/m2t-live-progress.php')) { require
  ...; } else { <one warning, only in the phpunit process> }`.
- GraphQL: `m2t-graphql test` adds `-d
  auto_prepend_file=/m2t/lib/m2t-live-progress.php` only when that file is
  readable; otherwise it prints the one warning itself.

Alternatives rejected: `--debug` (replaces the native summary and printers),
`--log-events-text`/`--log-events-verbose-text` (assertion values, telemetry,
full payloads), `--teamcity` (inlines messages and diffs, replaces printers),
`--testdox` (changes stdout), editing or overlaying the consumer XML with an
`<extensions>` entry (consumer-owned file; GraphQL `check_xml` contract),
filtering a stream with grep (buffering and dropped diagnostics).

### D5. Failure naming on the GraphQL host

`cmd_graphql.sh` keeps a local `failed_stage` set by each host stage that
fails (`services`, `snapshot sync`, `preparation`, `HTTP readiness`). After
`m2t-graphql test`, the runner may have failed during PHPUnit, the empty-suite
guard or post-test hygiene. Its exit status alone does not identify which:
`runner/bin/m2t-graphql` preserves an earlier PHPUnit failure even when a
subsequent restore fails. Do not assign `failed_stage=PHPUnit` merely because
the runner command returned nonzero.

The host generates a per-invocation, non-secret freshness token and passes it
to `m2t-graphql test` through its existing `docker compose exec` environment.
The runner clears `/m2t/out/test-failure-stage` (the existing per-instance
tmpfs, not a persistent run log or registry) at the start of each `test`
invocation and atomically writes a bounded
`v1<TAB><token><TAB>PHPUnit<TAB><status>` marker when PHPUnit or the
empty-discovery guard fails. A later hygiene failure overwrites it with
`v1<TAB><token><TAB>data hygiene<TAB><hygiene-status>` before runner exit.
The marker is advisory observability only: failure to write it cannot change
the run's status, reports or cleanup. The host reads it under the existing
instance lock only after a nonzero runner return and accepts only the current
token, these exact stage names and a decimal nonzero stage status. A missing,
malformed or stale marker (including when Docker never starts the runner)
falls back to `test run`, never an assumed PHPUnit failure. Neither the host
nor the runner changes `DIRTY` to `READY` after failed restore; existing
quarantine and later recovery remain authoritative. No test selection or
consumer file is changed.

The summary is `GraphQL <stage> failed (status N); service diagnostics follow`
when stage status equals the final run status, or `GraphQL <stage> failed
(stage status S; run status N); service diagnostics follow` when an earlier
PHPUnit failure N takes precedence over a later hygiene failure S. Preserve
the failing command's diagnostic, the service and Magento log excerpts, JUnit
and timings export and the original return code. `m2t_record_last_run` stays
where it is. The stage result lines in the runner are independent of this
host summary and show hygiene failure even when the final exit code remains
the earlier PHPUnit code. Keep #14's `failed_services` condition: when
readiness itself fails, `m2t_services_ready` already printed bounded,
redacted failed-service output, so do not reintroduce a raw blanket Compose
log dump. For failures after successful readiness, retain the current redacted
service/Magento excerpts and JUnit/timings export. The ephemeral failure
stage signal supplements only the GraphQL test result and never replaces the
integration runner's `/m2t/out/phase` marker.

### D6. Test plan (risk-based, per TEST_STRATEGY)

| Scenario | Acceptance criterion / risk | Layer | Proving test |
|---|---|---|---|
| Stage line format, duration, `m2t_die` and bare errexit with active/nested stage, original EXIT cleanup, helpers return 0 and do not touch TSV | Exactly one outcome per stage, no changed status or cleanup | Unit (Bats) | New cases in `tests/runner/lib.bats` |
| Selection line precedes the first docker call, for `test` and `graphql`; none on usage error | Selection announced; usage errors unchanged | CLI (Bats, stubbed docker) | New `tests/cli/progress.bats` |
| `m2t test` stage order start/done for image, vendor, lock, services, snapshot; with `--timings` TSV phases unchanged | Live stages; TSV compatibility | CLI (Bats) | Extend `tests/cli/timings.bats` (exact phase list) + `progress.bats` |
| `m2t test` services return 69 after `m2t_services_ready` exhausts recovery | Stage-named failure alongside existing redacted diagnostic, exit 69 | CLI (Bats) | Extend `tests/cli/readiness.bats` and new `progress.bats` |
| Integration/GraphQL readiness recovers AMQP on the bounded retry | Exactly one services start/result pair after retry; no false first-attempt failure and unchanged #14 recovery/redacted diagnostics | CLI (Bats) | Extend `tests/cli/readiness.bats` and `tests/cli/graphql-command.bats` |
| Final readiness failure, daemon loss or snapshot input unreadable | One failed services/snapshot stage with original 69/78, #14 redaction and #13 path diagnostic, no later stage; preserve integration stale-report guard | CLI (Bats) | Extend `tests/cli/readiness.bats`, `tests/cli/timings.bats` and `progress.bats` |
| Integration preparation versus PHPUnit failure, stale runner marker | Granular runner lines coexist with #14 `preparation`/`phpunit` summary and pre-run output invalidation; status/TSV unchanged | CLI (Bats) | Extend `tests/cli/timings.bats` and `tests/runner/args.bats` |
| GraphQL probe failure | Readiness named, exit 69, no PHPUnit call | CLI (Bats) | Extend `tests/cli/graphql-command.bats` |
| GraphQL preparation failure; failing PHPUnit with reports | Stage named; reports and status preserved | CLI (Bats) | Extend the two existing report tests in `graphql-command.bats` |
| PHPUnit fails but GraphQL restore succeeds | Hygiene says done, marker remains PHPUnit; earlier status 1 and JUnit/TSV retained | Runner live + CLI (Bats) | `tests/live/live-progress.sh` for test behavior; extend report test in `graphql-command.bats` and verify hygiene in the live test run |
| PHPUnit passes but empty JUnit discovery guard rejects selection | PHPUnit stage ends after guard as failed 64, never done; hygiene and reports preserved | Runner (controlled JUnit fixture) + CLI (Bats) | Extend `tests/live/graphql-state.sh` or a focused runner fixture and `tests/cli/graphql-command.bats` to assert marker/summary, exact status 64 and no false success line |
| Baseline restore fails after PHPUnit, with and without an earlier PHPUnit failure | Restore and hygiene failure lines with actual stage status, original restore diagnostic, DIRTY quarantine, JUnit and partial TSV retained; final 69 without earlier failure or original PHPUnit status when earlier failure exists; host names hygiene, not PHPUnit | Runner live (controlled restore fault) + CLI (Bats) | Extend `tests/live/graphql-state.sh` fault-injection fixture and `tests/cli/graphql-command.bats` for valid/missing marker, differing stage/run statuses, unchanged export and status |
| AMQP one-retry succeeds | Exactly one `services` result line (subshell risk) | CLI (Bats) | Extend existing AMQP test in `graphql-command.bats` |
| Prologue: missing autoloader -> one warning, script exit code kept; non-`phpunit` argv -> silent; fake PHPUnit event API stub -> exact line format, no message text; PHP syntax | Fail-open; line format; no leaks | Runner (Bats, php in test image) | New `tests/runner/live-progress.bats` with a fake `vendor/` in `$BATS_TEST_TMPDIR` |
| Image ships the loader at `/m2t/lib` and it lints | Payload present, not shadowed by tmpfs | Image smoke | Extend `tests/image-smoke.sh` |
| Real PHPUnit 10.5: pass, assertion failure with diff, data set, skip, error, risky, separate process, sleeping test proves lines arrive before exit, secret sentinel absent from stderr; JUnit written; exit 1 | Live per-test lines; native summary; isolation; leaks | Live (Docker, network for Composer) | New `tests/live/live-progress.sh <image>` with pinned `tests/fixtures/phpunit10/composer.{json,lock}` |
| Payload removed from a derived image | Fail-open end to end | Live | Same script, second phase |
| Real consumer GraphQL (cold and warm) and integration runs piped through `cat` (no TTY) | End-to-end live output, Magento bootstrap coexistence, restore/hygiene lines | Live (manual, Docker + consumer worktree) | Recorded in the PR; the opt-in `graphql-consumer-example.yml` greps `run.log` for selection, stage and `Test Started (` lines |

Runner stage placement inside `m2t-graphql` and `m2t-run` is not fully
unit-testable without a database; cover the empty-discovery and restore
failure transitions with existing controlled live GraphQL fixtures, then
verify the full path in the test project. No existing test is removed or weakened.

## Risks / Trade-offs

- [Early autoload in Magento bootstrap] Loading Composer's autoloader before
  PHPUnit could interact with Magento's `app/autoload.php` or its PHPUnit
  subscribers -> loader is idempotent; real consumer integration and GraphQL runs
  are mandatory before merge; fail-open keeps tests running if activation throws.
- [Isolated children] Child stderr output becomes a test error -> argv-based
  activation makes children silent; the live script runs a separate-process test.
- [PHPUnit 11/12 API drift] -> check the tracer interface, registration API
  and required event classes before registering; absent or incompatible API
  fails open with one warning. Real PHPUnit 10.5 is the supported proof;
  versions not exercised in CI receive no compatibility guarantee.
- [Interleaving] PHPUnit stdout dots and stderr lines interleave in merged
  logs -> cosmetic; each line is written whole.
- [Log volume] about two lines per test plus stage lines -> accepted; the
  issue requires always-on output.
- [One-time rebuild] New image ID invalidates the vendor cache key and the
  GraphQL fingerprint -> expected one cold run; noted in README.
- [Concurrent milestone work] #14 and #13 have merged and their code is now
  in this published branch through a merge commit, not a rebase. Instrument
  the existing `m2t_services_ready`, redacted diagnostics and `m2t-run`
  marker without replacing them or changing #13's copy/exclusion behavior.
  Review and strict validation of the new exact proposal revision remain
  required before Apply; the previous `65dbda3` review is not transferable.
  #12 (run registry) and #15 (grouped runs) touch nearby functions and need
  conflict coordination if they merge before #11 implementation.

## Migration Plan

No data migration. The next run builds (checkout) or pulls (published) the new
runner image and rebuilds vendor and the GraphQL sandbox once. Rollback:
revert the change or pin the previous image; no consumer file is modified.

Expected touched files (for orchestration):
`skills/m2t-integration-tests/scripts/lib/{common,cmd_test,cmd_graphql,cli}.sh`,
`skills/m2t-integration-tests/SKILL.md`, `README.md`,
`runner/bin/{m2t-run,m2t-install-config,m2t-graphql}` (and
`m2t-graphql-probe` only if its messages need the stage helpers),
`runner/php/m2t-live-progress.php`, `runner/Dockerfile`,
`tests/runner/{lib,live-progress}.bats`,
`tests/cli/{progress,timings,graphql-command}.bats`, `tests/image-smoke.sh`,
`tests/live/live-progress.sh`, `tests/fixtures/phpunit10/`,
`.github/workflows/graphql-consumer-example.yml`.
