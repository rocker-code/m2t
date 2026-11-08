# Tasks

Implementation complete against independently approved and validated revision
`95edd2526842117b2761c5a1aa2362fc8832c92f`, repinned after independently approved
editorial-only correction to `6b7675f9d4799f9332d045cd8c76c7aaf72051db`.
See verification.md for the manual
requirement/code/test matrix, final gate evidence and residual calibration limits.

## 1. Shared clock and phase/progress correctness

- [x] 1.1 After independent exact-revision plan approval and in a fresh Apply session, implement the bounded shared full-nanosecond readers/elapsed formatter in common.sh (D1/D2); extend timings.bats with leading-zero `.070/.007/.001`, equal endpoints, second-boundary/sub-ms truncation, real negative deltas and failed/malformed clock reads. Verify fixed uutils regression outputs and real GNU conversions without changing the host clock; record base failure and candidate success.
- [x] 1.2 Wire both sequential and independent owned-stage timer endpoints to that API, preserving explicit/mirrored TSV destinations, valid number format, opt-in no-op and stage ownership/outer state. Extend timings.bats, progress.bats and runner/lib.bats; verify signed negatives, `invalid` seconds, unavailable live duration, original 0/2/preparation/interruption statuses and exactly-once EXIT finalization with separate streams.
- [x] 1.3 Document the internal clock contract, generic failure diagnostic and civil-clock limitation adjacent to the helpers and in the existing timing documentation; verify no monotonic guarantee, clamp, stale endpoint or functional-command conditional wrapper was introduced.

## 2. Remaining host consumers and registry compatibility

- [x] 2.1 Replace inline GraphQL prerequisite/lock and readiness diagnostic endpoint pairs using the same API without moving boundaries or lock/recovery work. Extend graphql-command.bats/readiness.bats with deterministic timestamps and failure cases; verify phase order, mirror equality, status propagation, single AMQP retry and no extra service calls.
- [x] 2.2 Update registry full-precision UTC delegation and both endpoints of fingerprint/run duration calculations; explicitly guard malformed clock reads using existing fail-open publication boundaries. Extend run-registry.bats/runs.bats for `.070Z`, 356 integer ms, genuine signed negative deltas and malformed-read warnings; verify no fabricated record, invalid JSON, new field type/state or raw clock-output leak, while command status and identity/liveness rules remain unchanged.
- [x] 2.3 Add explicit local successful-UTC-read guards in cmd_runs.sh (human show / JSON list) and cmd_batch.sh (created/finished assignments, renderer and human query), before rendering/publishing or assigning timestamp state; propagate failure without relying on printf status or errexit. Extend runs.bats/groups.bats with failed/malformed UTC reads: query exit 1 with no empty/stale verified claim, renderer fails before JSON, valid `.070Z` remains compatible. Verify guarded/conditional invocation as well as `set -euo pipefail`; no new schema or lifecycle.
- [x] 2.4 Wire failed UTC reads into existing mandatory batch evidence handling: initial failure starts no child; final timestamp/render/publication failure after child 0 yields 69 with no newly passed root/final-attempt success, prior child 76 and applicable cancellation 130 remain authoritative. Extend existing groups.bats publication/status fixtures using real renderer plus clock injection, including a later read recovering so a failed finish read cannot be forgotten. Retain prior evidence; no retry, no fail-open batch success or timestamp fabrication.
- [x] 2.5 Verify inherited valid UTC and run/batch v1 verify/export/equivalent-input paths with representative groups.bats/runner/groups.bats fixtures. Update affected timing/registry documentation to distinguish run telemetry, query failure and mandatory batch evidence; audit runtime `%3N` occurrences against D3 and record intentional non-runtime/live-experiment exclusions, without changing unrelated batch semantics or old records.

## 3. Report rejection proof and final integration gates

- [x] 3.1 Extend tests/benchmark/report_test.py with cheap synthetic TSV evidence exercising the existing rejecting path for a signed negative and `invalid` duration, plus a valid corrected duration. Preserve functional/report failure precedence and all raw files; verify Python unit discovery passes, without launching Magento or changing benchmark acceptance policy.
- [x] 3.2 Run the focused D4 command and then every final existing runner-image test gate (full tests/run.sh, Python units, ShellCheck, image smoke, benchmark PHP syntax and Compose no-host-port render); record exact candidate SHA, commands/results and requirement-to-code/test mapping. No native/heavy benchmark or hosted dispatch; failed/NOT RUN gates must remain explicit.
- [x] 3.3 Verify the final diff is limited to this prerequisite, run official strict validation, and document residual civil-clock/uncertified-baseline limits and rollback in the handoff. Confirm #1 remains open with no numeric limit, no CI/policy/cleanup/OPcache/host-setting change and no inferred calibration success.

## Workflow follow-up

- Independent plan review must bind to the exact proposal commit before PLAN_VALIDATED or fresh Apply; no routine owner approval request is needed.
- After implementation and all required proof, archive this prerequisite on the same issue branch using the official workflow; inspect synchronized live specs and archived artifacts in the eventual same #1 PR. Do not close #1 for the prerequisite alone or open a premature separate PR.
- Only after correctness and resource suitability are verified may baseline collection resume. Multiple comparable local samples and independent compatible current hosted variability evidence are still prerequisites to a numeric-budget proposal. No paid/hosted dispatch is authorized here.
