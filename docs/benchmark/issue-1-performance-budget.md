# Fixed benchmark operational performance guard

The existing manual [benchmark workflow](../../.github/workflows/benchmark.yml)
now enforces [`tests/benchmark/budget.json`](../../tests/benchmark/budget.json),
policy **`repeat-phpunit-operational-v1`**. It does not run a new job or change
the tested application's pipeline, runtime, cleanup or isolation.

## Scenario and metric

- Scenario: `tests/benchmark/EnvironmentTest.php`, installed as
  `dev/tests/integration/testsuite/M2tBenchmark/EnvironmentTest.php`.
- Scenario SHA-256: `e58c79135007f91507693564b17d94b14b7a176d81111d09f6aa74295d78c0db`.
- Fixture/default: `ef8cdede65028640094c534202baf8d237681074`; OPcache CLI **1**.
- Configured runner: `ubuntu-24.04`, descriptive, not a CPU gate.
- Metric: **`repeat.phpunit.seconds`**, the `phpunit` row of `repeat.tsv`.
  Both first and repeat commands must succeed with complete valid reports.
  The first execution is diagnostic, not another budget. Image/vendor/services
  acquired before PHPUnit are excluded. Bootstrap and JUnit are nested
  diagnostics: never add them to PHPUnit, or substitute command wall time.

The supported initial limit is **30 seconds inclusive**: 29.999 and 30.000 pass;
30.001 fails. Comparison uses decimal report text without pre-rounding.
Predictable scenario-digest, resolved fixture-SHA or requested OPcache mismatch
fails preflight before preparing the fixture or launching M2T. The dispatch
inputs/options remain available, but another fixture or OPcache0 requires an
explicitly compatible, reviewed versioned policy; there is no silent bypass.
Measured bootstrap OPcache is checked as well.

## Reference and transparent margin

These historical runs used Blacksmith (all attempt 1). The 30-second limit
remains in force on GitHub-hosted runners pending new measurements.

| Run | Repeat PHPUnit seconds |
|---|---:|
| [42528505540](https://github.com/rocker-code/m2t/actions/runs/42528505540) | 19.170 |
| [42528920203](https://github.com/rocker-code/m2t/actions/runs/42528920203) | 22.565 |
| [42529275805](https://github.com/rocker-code/m2t/actions/runs/42529275805) | 21.249 |

Measured M2T: `3655d402a2221feca7d200e3186951f4c8855eb3`.
[PR #22](https://github.com/rocker-code/m2t/pull/22) delivered clock correctness,
not this guard. See the unchanged [hosted report](issue-1-hosted-baseline.md)
and [historical local report](issue-1-baseline.md) for their original caveats.

Maximum 22.565 + observed span (22.565 − 19.170 = 3.395) = **25.960 s**.
Round upward to a coarse **5-second operational boundary**: **30 s**.
The extra 4.040 s avoids millisecond-tight tuning to three mixed-hardware
observations; total headroom is **7.435 s (~32.95%)** over the slowest reference.
The 5-second granularity is an explicit engineering choice, not an inferred
statistical parameter. This is a conservative initial operational guard, not
an optimization or a guarantee of a particular false-positive rate.

**Best-effort current runner:** AMD/Intel hardware, cache and host variation can
cause noise. These observations are not a compatible certified hardware cohort,
P95/P99, confidence interval or new baseline. The simplified owner decision
accepts this limitation without requiring new samples, immutable CPU/service
identity or specialized infrastructure. Historical calibration caveats remain
true, but are no longer prerequisites to this first operational version.

## Results and precedence

Output `<out>/budget.json` (distinct from the versioned configuration) has schema
`m2t-benchmark-budget/v1`, policy ID/config digest, scenario/metric, outcome/reason,
measured/limit/signed **observed − limit** seconds, exact native child statuses,
available source/runner/configuration, secondary diagnostics and noise warning.
`summary.md` includes the same decision. Example: 31 / 30 / **+1.000 s**.
Unavailable measurement/difference are JSON null, never invented zero or pass.
Policy fields are null when configuration could not be loaded.

| Outcome | Meaning |
|---|---|
| `passed` | Both commands/reports valid; repeat PHPUnit ≤ limit |
| `performance_regression` | Valid repeat PHPUnit > limit |
| `functional_failure` | Nonzero child with trustworthy failing PHPUnit/JUnit evidence |
| `infrastructure_failure` | Native preparation-phase failure, probe/evaluator or required artifact I/O failure |
| `command_failure` | Exact nonzero child status retained, but attribution unavailable |
| `invalid_measurement` | Successful child but missing/malformed/incomplete required evidence |
| `invalid_configuration` | Missing/invalid policy or incompatible fixed workload/mode |

The wrapper exits 0 only for `passed`; all other outcomes exit 1. Native CLI
statuses remain unchanged and recorded in `runs.json`/`budget.json`. Native
failure takes precedence over parsing/timing errors; secondary report errors
cannot replace the original reason with a performance verdict. Successful
commands require unique valid TSV rows/statuses, finite nonnegative durations,
all required phases, two passing unskipped tests with consistent JUnit counts,
completed bootstrap, enabled cleanup and matching effective OPcache.

Available `first/repeat.log`, raw TSV/JUnit/bootstrap, metadata/results survive
failures and are not rewritten to pass. Finalization begins before preparation;
artifacts are written independently. Unwritable storage fails explicitly (it
cannot guarantee a file was physically written). Existing `always()` upload and
instance removal remain independent of guard validity. No `continue-on-error`,
retry or additional hosted benchmark is introduced.

## Reviewed adjustment and validation limits

Change the explicit versioned `limit_seconds`, bump `policy_id`, and document
observed false positives/new evidence and rationale through normal review.
There is no hidden environment/dispatch limit override or automatic tuning.
Rollback to report-only behavior also requires an explicit reviewed change;
do not silently raise/disable the guard for a failing candidate.

Validation uses decimal unit boundaries, real parser/wrapper synthetic CLI
fixtures and offline replay of existing real artifacts, plus existing full
local/PR gates. Offline replay is **not a new measurement/baseline**. No new
hosted guard execution is claimed: the prior three-dispatch authorization is
exhausted. No additional collection, billing/add-on, service or source changes
are required or authorized by this guard.
