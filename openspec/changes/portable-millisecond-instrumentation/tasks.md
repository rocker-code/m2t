# Tasks

Planning status: SPECIFIED / READY FOR PLAN REVIEW, not PLAN_VALIDATED.
All implementation tasks deliberately remain unchecked. See design.md D4 for
the requirement/risk/boundary evidence matrix and exact focused commands.

## 1. Shared clock and phase/progress correctness

- [ ] 1.1 After independent exact-revision plan approval and in a fresh Apply session, implement the bounded shared full-nanosecond readers/elapsed formatter in common.sh (D1/D2); extend timings.bats with leading-zero `.070/.007/.001`, equal endpoints, second-boundary/sub-ms truncation, real negative deltas and failed/malformed clock reads. Verify fixed uutils regression outputs and real GNU conversions without changing the host clock; record base failure and candidate success.
- [ ] 1.2 Wire both sequential and independent owned-stage timer endpoints to that API, preserving explicit/mirrored TSV destinations, valid number format, opt-in no-op and stage ownership/outer state. Extend timings.bats, progress.bats and runner/lib.bats; verify signed negatives, `invalid` seconds, unavailable live duration, original 0/2/preparation/interruption statuses and exactly-once EXIT finalization with separate streams.
- [ ] 1.3 Document the internal clock contract, generic failure diagnostic and civil-clock limitation adjacent to the helpers and in the existing timing documentation; verify no monotonic guarantee, clamp, stale endpoint or functional-command conditional wrapper was introduced.

## 2. Remaining host consumers and registry compatibility

- [ ] 2.1 Replace inline GraphQL prerequisite/lock and readiness diagnostic endpoint pairs using the same API without moving boundaries or lock/recovery work. Extend graphql-command.bats/readiness.bats with deterministic timestamps and failure cases; verify phase order, mirror equality, status propagation, single AMQP retry and no extra service calls.
- [ ] 2.2 Update registry full-precision UTC delegation and both endpoints of fingerprint/run duration calculations; explicitly guard malformed clock reads using existing fail-open publication boundaries. Extend run-registry.bats/runs.bats for `.070Z`, 356 integer ms, genuine signed negative deltas and malformed-read warnings; verify no fabricated record, invalid JSON, new field type/state or raw clock-output leak, while command status and identity/liveness rules remain unchanged.
- [ ] 2.3 Verify transitive batch UTC timestamps and existing run/batch v1 verify/export/equivalent-input paths with representative groups.bats and runner/groups.bats fixtures. Update affected timing/registry documentation; audit runtime `%3N` occurrences against D3 and record intentional non-runtime/live-experiment exclusions, without modifying unrelated batch semantics or old records.

## 3. Report rejection proof and final integration gates

- [ ] 3.1 Extend tests/benchmark/report_test.py with cheap synthetic TSV evidence exercising the existing rejecting path for a signed negative and `invalid` duration, plus a valid corrected duration. Preserve functional/report failure precedence and all raw files; verify Python unit discovery passes, without launching Magento or changing benchmark acceptance policy.
- [ ] 3.2 Run the focused D4 command and then every final existing runner-image test gate (full tests/run.sh, Python units, ShellCheck, image smoke, benchmark PHP syntax and Compose no-host-port render); record exact candidate SHA, commands/results and requirement-to-code/test mapping. No native/heavy benchmark or hosted dispatch; failed/NOT RUN gates must remain explicit.
- [ ] 3.3 Verify the final diff is limited to this prerequisite, run official strict validation, and document residual civil-clock/uncertified-baseline limits and rollback in the handoff. Confirm #1 remains open with no numeric limit, no CI/policy/cleanup/OPcache/host-setting change and no inferred calibration success.

## Workflow follow-up

- Independent plan review must bind to the exact proposal commit before PLAN_VALIDATED or fresh Apply; no routine owner approval request is needed.
- After implementation and all required proof, archive this prerequisite on the same issue branch using the official workflow; inspect synchronized live specs and archived artifacts in the eventual same #1 PR. Do not close #1 for the prerequisite alone or open a premature separate PR.
- Only after correctness and resource suitability are verified may baseline collection resume. Multiple comparable local samples and independent compatible current hosted variability evidence are still prerequisites to a numeric-budget proposal. No paid/hosted dispatch is authorized here.
