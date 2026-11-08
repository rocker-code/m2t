# Proposal

## Why

The current benchmark records valid timings but cannot fail a meaningful slowdown. Issue #1's owner-edited decision of 08/11/2026 explicitly authorizes a pragmatic guard using existing evidence, replacing advanced environment capture/cohort calibration as a prerequisite.

## What Changes

- Evaluate exactly the existing repeat-command PHPUnit phase, after functional/report validity checks, against an explicit versioned initial limit of **30 seconds**.
- Add versioned benchmark policy configuration with scenario/fixture/OPcache identity, reference run links/values and documented margin rationale; no automatic tuning or hidden environment override.
- Classify pass, performance regression, functional/infrastructure failure, invalid measurement and invalid configuration separately. Preserve exact native child statuses in results and never compare invalid/incomplete measurements.
- Add a machine-readable budget result and summary with scenario, observed time, limit, signed difference, policy version and available runner/configuration.
- Preserve the existing manual workflow, artifact upload and cleanup even on guard failure. Document best-effort mixed-hardware reference and future evidence-backed adjustment.

## Capabilities

### New Capabilities

- `benchmark-performance-budget`: versioned operational limit, valid-report evaluation, explicit outcome classification and failure evidence for the fixed benchmark.

### Modified Capabilities

None. Runtime observability/snapshot/registry/batch contracts remain unchanged; the guard consumes existing reports in the benchmark wrapper only.

## Impact

Future Apply: `tests/benchmark/run.py`, a small standard-library evaluator/configuration beside it, `*_test.py` fixtures, `.github/workflows/benchmark.yml` (pin default fixture and explain guarded settings only), and benchmark documentation. No runtime shell/runner/Compose changes, new dependency/job/action, CPU/service identity gate, hardware matrix or performance optimization.

Initial 30 s is an operational engineering choice: observed maximum 22.565 s + observed span 3.395 s = 25.960 s, rounded upward to the next coarse 5-second operational boundary = 30 s. Additional 4.040 s rounding headroom deliberately avoids tuning to millisecond noise from only three mixed-hardware observations. Total headroom above the maximum is 7.435 s (~32.95%); this is not a percentile, confidence or guaranteed false-positive rate. See design D2.

Authority: current https://github.com/rocker-code/m2t/issues/1 body edited 2026-11-08T22:38:05Z, confirmed by comment 6728150314. Supersedes capture prerequisite comment 6728083387. Planning only; independent exact-revision review precedes fresh Apply. Existing three-dispatch cap remains exhausted; no new hosted run/cost, billing/add-on change or source/DDEV access is authorized. Issue remains OPEN until actual implementation/review/delivery; this plan targets its simplified acceptance criteria, not another prerequisite.
