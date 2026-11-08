# Design

## Context

See proposal.md and `docs/benchmark/issue-1-baseline.md` for motivation and the
safe synthetic reproducer. Runtime base is `0f9c12535fcef38356f6d664ea4bea5ee8ab6f43`;
parent docs commit is `8573188722c555d619bf2623b8a728c7c7b1bab2`.
The immutable `common.sh` reproduces `prerequisites\t0.-274\t0` from two
increasing fixed instants under host uutils 0.12.0. This proves the formatting
mechanism, not the original run's unlogged endpoints. No timer-clobber or
concurrency evidence was found. GNU date in the runner may be unaffected.

`common.sh` is sourced on the host and copied by `runner/Dockerfile` for
`m2t-lib.sh`. Sequential TSV timers and independent owned stage timers share
this file, but MUST NOT share timer state. Registry helpers are host-only;
batch timestamps call `m2t_run_now`. Existing `benchmark-phase-timings` remains
an unrelated partially completed active change, not the new prerequisite.

## Goals / Non-Goals

**Goals:** correctness of one coherent shell clock-reading boundary, not speed;
cheap deterministic proof on affected and unaffected date implementations;
explicitly invalid timing evidence while preserving functional execution.

**Non-Goals:** replacing civil time with monotonic time, retroactively repairing
raw records, optimizing fingerprint capture, changing bootstrap PHP `hrtime`,
Python `time.monotonic`, seconds-only retention logic, tokens/run-ID generation,
or standalone `tests/live/run-registry.sh` benchmark collection. Existing full
required CI stays intact. No new Magento/database integration boundary changes.

## Decisions

### D1. Full nanoseconds, then explicit truncation; no new dependency

Add a small shared clock API in `common.sh`: `m2t_clock_ms` emits epoch
milliseconds; `m2t_clock_utc` emits `YYYY-MM-DDTHH:MM:SS.mmmZ`; shared elapsed
formatting handles milliseconds without copying sign/fraction logic. Names are
internal, not user options. Use a single `date` invocation per observation,
`LC_ALL=C date +%s%N` for epoch reads, and full `%N` with UTC date/time for UTC
reads, then remove six trailing fractional digits using Bash string operations.
Do not read seconds and fractions separately across a boundary. Do not compute
full epoch nanoseconds arithmetically before truncation (overflow risk).

Validate command status and the entire output before arithmetic: exactly nine
nanosecond digits, bounded positive epoch seconds fitting signed shell arithmetic
after conversion, and the full UTC shape. Strip leading zeros explicitly before
numeric evaluation so Bash never interprets fractions as octal. Reject literal
`N`, truncated/multiline/oversized/non-numeric output and failed commands; no
coarse fallback. These constraints cover current supported dates, not arbitrary
pre-epoch/time-travel timestamp input. Helpers return failure, with no fabricated
numeric output. Callers guard only instrumentation, never the functional command.

Alternative `%s%3N` is the demonstrated defect. Splitting seconds/fractions uses
two observations and risks inconsistent epochs. Adding Python/PHP/perl on the
host solely for timing contradicts the existing dependency contract. Full `%N`
already works on the host and GNU runner toolchain; no install or settings change.

### D2. Keep civil clock semantics and handle invalid evidence

This correction removes formatting error; it cannot prevent a real NTP/manual
clock step. A Linux `/proc/uptime` approach would add a different, coarser elapsed
source with suspend/time-namespace semantics and require distinct persisted
origins. Python/PHP monotonic clocks would add host runtime cost/dependencies.
Those changes are unnecessary to prove this defect and risk mixing persisted
epoch timestamps with monotonic durations. Therefore do not silently switch
clocks or claim monotonic guarantees. Independent clock reads are observations,
not atomic pairs; no cross-host or host/runner timestamp subtraction is added.

For TSV, valid zero is `0.000`; valid positive deltas retain three fractional
digits. Genuine negative deltas use a single leading sign and absolute fraction
(e.g. `-0.356`, `-1.002`), never `0.-356`. Malformed/unreadable endpoints yield
literal `invalid` in seconds plus a generic warning, preserving phase and status.
Both destinations receive the same row; mirror failures keep their existing
best-effort guard while explicit user-file I/O failures keep current behavior.
The existing benchmark parser rejects negative floats and nonnumeric values;
never relax that guard, filter a row, apply abs(), clamp to zero or reuse a stale
endpoint. On recovery, a sequential timer advances to the current valid endpoint;
an interval spanning an invalid start stays invalid, never zero.

For progress/readiness, invalid endpoints or backwards intervals yield an
explicit `duration unavailable` result with the actual success/failure status.
Stage start/end, owner/outer stack and traps still close exactly once; printing
an unavailable duration is not a functional failure or a stage success override.

Registry numeric backward deltas stay signed integers, already a JSON number;
they are invalid calibration evidence, not a new state. For a malformed required
clock read, return failure within the existing guarded registry operation and
warn, rather than write malformed JSON, invent a timestamp, change field types
or overwrite an existing record with fabricated evidence. Clock failure may
leave evidence unavailable/incomplete as with existing registry failures; a
later witnessed/query record still follows existing liveness/integrity rules.
Do not add a nullable `capture_ms`, change v1 semantics, or migrate old records.

#### R1 correction: explicit consumer guards, three distinct failure boundaries

Independent review [R1](https://github.com/rocker-code/m2t/issues/1#issuecomment-6726777384)
is **VALID / MUST FIX**. Current `cmd_runs.sh:51` and `cmd_batch.sh:196,661`
embed a clock substitution inside rendering commands. `printf` can succeed with
an empty substitution even under `set -euo pipefail`; helper failure alone is
insufficient. Also inspect assignment sites `cmd_runs.sh:34` and
`cmd_batch.sh:467,633`. Explicitly obtain a successful validated timestamp into
a local value **before** the relevant printf/render/publish or persistent state
assignment; branch on failure and return/propagate it explicitly. Never rely on
errexit, enclosing command status, or a previously retained timestamp. Format
validation belongs to the shared reader; guards must honor its failure result.

| Boundary | Required behavior on failed/malformed UTC read |
|---|---|
| Run telemetry initialization/update/finalization (`run_registry.sh`) | Existing warn-and-unavailable operation; no fabricated publication and no change to underlying single-run functional status |
| Run queries (`cmd_runs.sh`, including human show and JSON list) | Explicit query failure (1), not an exit-0 document/summary claiming an empty or stale verification time; acquire the timestamp before printing its header/field. Reconciliation must propagate clock failure rather than rendering invalid evidence |
| Batch renderer / query (`cmd_batch.sh`) | Renderer returns failure before emitting JSON if its required verification read fails; human query guards the read before its verified summary. Query returns 1 on clock failure, not a verified document; no new timestamp-null schema exception |
| Batch initialization/publication/finalization (`cmd_batch.sh`) | Mandatory evidence, not optional telemetry: failed creation/read/publication stops progression (initial failure launches no child). Use existing incompleteness/69 path when no earlier nonzero status; preserve first nonzero child status and applicable interruption 130. A final timestamp/renderer failure must not publish a newly passed terminal root or successful final attempt, even if a subsequent clock read recovers |

Use existing batch publication checks (`:533,574,618,637–641`) and status
precedence (`:596,614,621`) rather than adding a new state, retry or lifecycle.
At finalization, explicitly handle the finished-time read before terminal
publication; retain prior evidence and report the unavailable final result via
the existing failure path. A failed publication may leave an earlier valid
record, but cannot claim that record is a fresh verified successful completion.
This permits only local clock guards/error propagation in these two consumers,
not batch redesign, child-status policy changes or new liveness assumptions.

### D3. Complete bounded consumer inventory

All paths below are relative to `skills/m2t-integration-tests/scripts/lib/`.
Replace both endpoints together, keeping their present start/end locations.

| Consumer | Fields/state | Planned reuse / preservation |
|---|---|---|
| `common.sh` stage start/elapsed | `M2T_STAGE_STARTED`, outer-start stack | Shared epoch reader; independent ownership and one-decimal valid live output |
| `common.sh` sequential start/record | `M2T_TIMING_STARTED`, explicit TSV and run mirror | Shared reader/formatter; three-decimal rows and exact original phase/status |
| `cmd_graphql.sh` inline prerequisites/lock | local start/end and two initial rows | Same reader/formatter, including identical registry mirrors; lock placement unchanged |
| `instance.sh` readiness start/end | elapsed recovery/failure diagnostic | Same reader; no retry/timeouts/service/exit-policy changes |
| `run_registry.sh` fingerprint capture | local interval, `F_MS` / `code.capture_ms` | Same reader; hashing/input scope and identity decisions unchanged |
| `run_registry.sh` init/finalize | private `created_ms`, `times.duration_ms` | Same epoch reader on both ends, same integer-ms units |
| `run_registry.sh::m2t_run_now` | created/running/finished/verified UTC | Delegate to shared full-precision UTC reader, same `.mmmZ` |
| `cmd_runs.sh` via `m2t_run_now` | human show verification and JSON list verification | Explicit successful-read guard before rendering; query failure 1, not fail-open success |
| `cmd_batch.sh` via `m2t_run_now` | batch created/finished/renderer verification and human query UTC | Explicit local guards before assignment/render/publication; mandatory evidence failure and child/interruption status precedence per R1; no schema/lifecycle redesign |
| runner integration/GraphQL scripts via common helpers | phase TSV/live progress | Same payload and source path; no per-script timer fork |

`date +%s%N` progress tokens are uniqueness strings, not narrowed millisecond
measurements; retain them. Seconds-only gc cutoff and IDs keep their existing
semantics. Audit all runtime `%3N` uses so no affected duration endpoint or UTC
fraction remains on the defective path; do not rewrite archived docs or the
standalone live experiment merely to make a repository-wide grep empty.

### D4. Evidence matrix and bounded verification

CI performance diagnosis: **DIAGNOSED instrumentation mechanism**;
**INSUFFICIENT EVIDENCE for numeric budget or measured speedup**. One hypothesis:
full-width output removes the fractional formatting error. Cost is the same
one existing date subprocess per read plus cheap Bash validation/truncation;
no new service or heavyweight benchmark. Do not claim measured runtime savings.

| Scenario / acceptance or risk | Boundary / proving layer | Existing/new proving evidence |
|---|---|---|
| `.070 -> .426` gives 356 ms; `.007`, `.001` retain zeros | clock conversion and TSV | Extend `tests/cli/timings.bats` with fixed date outputs; actual host command in baseline report; GNU date real fixed instants inside existing test image |
| `.999999999 -> next .001999999` gives 2 ms; zero gives `0.000` | truncation/formatter unit | Same focused Bats suite, no sleep-dependent assertions |
| backwards `-0.356`, negative beyond one second; malformed/failing read | clock/formatter and parser rejection | Bats plus `tests/benchmark/report_test.py` using synthetic TSV and existing validation path; do not mock away the rejecting parser |
| original pass, PHPUnit 2, service/preparation failure, interruption | command wiring / synthetic integration | Extend/reuse `timings.bats`, `progress.bats`, `readiness.bats`, `graphql-command.bats`; assert separate streams, actual status, partial rows and no duplicate finalization with invalid clock |
| stage stack independent from sequential timer | common helper used in runner | Existing `tests/runner/lib.bats` and CLI progress ownership/outer-stage fixtures extended for unavailable duration |
| inline GraphQL lock/prerequisite rows and mirrors | synthetic host command | `graphql-command.bats` / `run-registry.bats` fixed clock, unchanged phase order and identical mirrored rows |
| registry UTC `.070Z`, capture/run 356 ms; malformed read guarded | private registry publication/query | Extend `run-registry.bats` / `runs.bats`; v1 parsing, signed integer delta, no raw invalid clock bytes, original result unaffected |
| inherited batch timestamp and v1/equivalence compatibility | batch/runner synthetic fixtures | Existing `tests/cli/groups.bats`, `tests/runner/groups.bats`, registry verify/export checks; representative corrected UTC test, no new Magento workload |
| UTC helper failure hidden by outer printf; query false verification | renderer/query unit and synthetic command | Extend `runs.bats` and `groups.bats`: stub UTC reader failure, assert query 1 and no empty/stale verified claim; batch renderer fails before JSON; retain valid `.070Z` proof. Exercise guarded/conditional callers as well as `set -euo pipefail`, so errexit cannot hide missing explicit returns |
| UTC failure at initial publication or finalization after child completion | mandatory batch evidence / synthetic integration | Extend existing `groups.bats` initial-publication and first-child-failure fixtures: real renderer with only clock read injected failing; initial failure launches no child; final read/render failure after child 0 returns 69 without newly passed terminal evidence, after child 76 preserves 76, and controlled cancellation preserves applicable 130. Include recovery of a later read to prove a failed finish read is not forgotten; no full combinatorial matrix |

Focused command after Apply:
`tests/run.sh tests/cli/timings.bats tests/cli/progress.bats tests/cli/readiness.bats tests/cli/graphql-command.bats tests/cli/run-registry.bats tests/cli/runs.bats tests/cli/groups.bats tests/runner/lib.bats tests/runner/groups.bats`.
Use existing Docker test images/fixtures; test container has stub Docker and a
read-only code mount. No Magento source, auth file, database or DDEV access is
needed. If a new clock unit test file is preferable, keep it in default discovery,
not a second harness. Testing on GNU alone is insufficient: deterministic uutils
regression outputs must be included and native host fixed instants compared.

Final gates after implementation remain the complete `tests/run.sh`, benchmark
Python units (`python3 -m unittest discover -s tests/benchmark -p '*_test.py'`),
ShellCheck with exactly the existing `runner-image.yml` arguments/exclusions,
`tests/image-smoke.sh m2t-runner:dev`, benchmark PHP syntax and Compose no-host-port
render from that workflow. Preserve every existing required assertion and gate;
focused success is not full CI. No native Magento benchmark is warranted by this
clock-only boundary. Any newly discovered concrete boundary change needs a
revised reviewed contract, not speculative heavy tests or weakened gates.

## Risks / Trade-offs

| Priority / risk | Mitigation / residual uncertainty |
|---|---|
| P1: incomplete consumer replacement / mixed precision | inventory above; change endpoint pairs together; runtime `%3N` audit and representative GraphQL/registry wiring proof |
| P1: instrumentation owns `set -e` or original status | guard helper reads only; no conditional wrapping of functional commands; synthetic success/failure/EXIT tests, unchanged explicit report I/O semantics |
| P1: silently fabricated successful measurement | signed backwards values and explicit malformed marker; existing benchmark rejects both; no zero/abs/stale fallback |
| P1: registry truth/schema/liveness regression | no type/state/identity algorithm changes; run telemetry remains fail-open, queries fail explicitly, mandatory batch evidence failure preserves child/interruption precedence; R1 synthetic guards plus verify/export/groups regressions |
| P2: date unsupported, output arithmetic overflow or octal | strict bounded format validation before arithmetic, reject unsupported read; nine-digit full fractions and explicit base-10 interpretation |
| P2: real civil clock steps / positive distortion | signed negatives observable; positive clock jumps remain possible and unprovable from two endpoints; no monotonic claim or automatic baseline certification |
| P2: over-attributing original incident | retain raw data; high mechanism confidence but original endpoints absent, only probable event attribution |
| P2: new dependency/collection cost or scope creep | existing Bash/date only; synthetic tests; no new paid dispatch, host settings, benchmarks, cleanup/OPcache changes |

## Migration Plan

No stored-record migration or data rewrite. Implement and validate in the same
issue branch only after independent plan review and exact-revision gate, in a
fresh Apply session. Existing runner image build naturally copies the helper;
host and image revisions must both be recorded in future measurements. Rollback
is reverting only the scoped code/test change through normal review; preserve
reports, mark affected measurements uncertified and keep calibration blocked.

After code/tests/strict validation, archive this prerequisite in the eventual #1
PR together with synchronized deltas, without closing #1 on this work alone.
Further local comparable baseline collection waits for corrected instrumentation
and low-contention resource headroom. Numeric-budget proposal still requires
multiple comparable samples and independent current hosted variability evidence;
this plan authorizes no paid dispatch or numeric limit. No unresolved material
owner decision remains; independent review of this plan is still pending.
