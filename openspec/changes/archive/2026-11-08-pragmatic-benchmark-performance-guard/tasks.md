# Tasks

## 1. Versioned policy and pure evaluator

- [x] 1.1 Add `tests/benchmark/budget.json` and standard-library evaluator/config loader per design D1–D3; verify supported v1 configuration, fixed scenario digest/fixture/mode and 30-second rationale against the three existing run values, with invalid/missing/bool/nonfinite/nonpositive config tests.
- [x] 1.2 Implement decimal inclusive comparison of valid repeat PHPUnit only; verify T1 29.999/30.000 passes and T2 30.001 fails with correct signed difference, independently of first/total/bootstrap/JUnit values.
- [x] 1.3 Document scenario, metric, initial margin, reference limitations and reviewed versioned adjustment process in `docs/benchmark/issue-1-performance-budget.md`; verify links/arithmetic/policy_id agree with configuration and old baseline reports remain byte-identical.

## 2. Valid reports, wrapper outcomes and preserved artifacts

- [x] 2.1 Integrate strict report validation and evaluator after both successful commands, preserving raw reports; extend `report_test.py` with T3 missing/duplicate/malformed/nonfinite/negative/incomplete report families, phase-status/JUnit/bootstrap/cleanup/OPcache validity and fixed-configuration mismatch, verifying no invalid evidence passes.
- [x] 2.2 Record exact child status before report parsing and implement D5 precedence/classification; verify T4 functional failure with malformed/excessive timings, preparation status 69 and unknown attribution retain original child results and never become performance regressions.
- [x] 2.3 Move encompassing finalization before prepare/initial metadata, write additive budget evidence/summary independently, and verify T5 regression/evaluator/early-prepare/write-error paths preserve available native artifacts, fail explicitly and never fabricate repeat results.
- [x] 2.4 Document outcome schema, nullable unavailable values, signed delta, process nonzero convention and artifact paths beside the policy documentation; verify actual-main synthetic fixtures exercise emitted 31/30/+1 and invalid/unavailable reports while existing five report assertions remain covered.

## 3. Existing workflow integration without new execution

- [x] 3.1 Pin benchmark fixture default to the configured immutable reference and clarify guarded OPcache mode while preserving input names/types/options, single measure command, runner, timeout, permissions, secrets, concurrency and always upload/down; verify static workflow invariants and synthetic nonzero wrapper behavior, without dispatch.
- [x] 3.2 Document best-effort runner noise and explicit configuration mismatch behavior, and verify workflow/default/policy/documentation agree; confirm no hardware identity gate, new action/job/cache/secret access, source application changes or hosted benchmark is introduced.

## 4. Final integration evidence

- [x] 4.1 Run full benchmark Python discovery and all existing applicable final commands from runner-image.yml (full Bats, ShellCheck, runner image smoke, scenario PHP syntax and Compose no-host-port rendering); record exact revisions, commands/results and any blocked prerequisite without weakening suites or launching a manual benchmark.
- [x] 4.2 Complete the design's requirement/scenario → code → test matrix, inspect scoped/runtime/workflow diff and preservation map, run official strict validation, and record automated implementation verifier NOT RUN when unavailable; verify T1–T5 evidence and all simplified issue acceptance criteria before closeout.

## Workflow follow-up

- Independent exact-plan review and coordination approval precede fresh Apply in this same reserved checkout; tasks above are not executed during planning.
- Archive/synchronize with official OpenSpec only after implementation/test/strict gates; inspect archived artifacts/live spec, then prepare-pr and independent audits through the normal workflow.
- Preserve original checkout/DDEV, historical reports/raw evidence and primary checkout. Issue #1 stays OPEN until actual reviewed delivery of the simplified guard.
- No fourth hosted dispatch, paid run, billing/add-on change or automatic recalibration is authorized. No new samples are required for this first implementation.
