# Design

## Context

See proposal.md. The owner edited issue #1 at 2026-11-08T22:38:05Z: in English paraphrase, work with what we have today. The body and coordination comment 6728150314 supersede the advanced capture/cohort prerequisite in comment 6728083387. Historical reports stay untouched; advanced calibration gaps are limitations, not blockers for this implementation.

Base runtime `3655d402a2221feca7d200e3186951f4c8855eb3` is delivered by PR #22 at `9c20c01d18867b64617f2994551354af44c185a3`. A normal merge of origin/main produced `972ff070a1b1f37c15aa6fbcc25782880710678a`, preserving documentation head `5628e5a79abf07df257b7bac6f1cb44206372cb0`; runtime was already identical. No clock reimplementation is needed.

`tests/benchmark/run.py` already prepares XML/bootstrap/scenario, runs first/repeat, writes raw logs/TSV/JUnit, validates OPcache/bootstrap/scenario and emits metadata/runs/summary. It has no threshold. Its finally starts after prepare/initial metadata, and float parsing permits non-finite values/duplicate phase overwrite. `report_test.py` has five cheap tests. `.github/workflows/benchmark.yml` is manual, contents:read, same Blacksmith runner and 35-minute operational timeout, one measure step, upload and down with `if: always()`. No new hosted run is needed to test the guard boundary.

## Goals / Non-Goals

**Goals:** implement the simplified issue's acceptance criteria with one versioned operational threshold, strict report validity and clear outcome/failure evidence.

**Non-Goals:** capture enhancement, hardware certification/cohorts, exact CPU/service IDs, infrastructure change, new performance experiment, false-positive model, automatic recalibration, pool purchase, new jobs/dependencies/cache actions, source application modifications. Three prior dispatches exhausted the authorization; no new collection or billing/add-on change. Tests use synthetic reports/mocked CLI, not a Magento baseline. The original checkout and DDEV remain untouched.

## Decisions

### D1 — Metric and integration boundary

Use `repeat.tsv` row `phpunit` (seconds), the existing shell phase around PHPUnit. It includes required Magento cleanup/install/bootstrap; excludes runner image/vendor/services acquired before PHPUnit. Evaluate only after the first and repeat commands have succeeded and their reports validated. First is still required to establish the existing same-instance repetition; it is diagnostic, not a second budget. Do not sum bootstrap/JUnit with PHPUnit or substitute command wall time. Baseline's formatter-fixed instrumented runtime is already delivered; no new clock changes.

Place a pure evaluator/config loader in `tests/benchmark/budget.py`, consumed by `run.py`; standard library only. Keep evaluator deterministic and separate from Docker/CLI orchestration. No public m2t flag or runtime change. Preserve existing metadata.json/runs.json fields/types and raw reports; add `budget.json` and summary sections. Do not impose new environment identity prerequisites.

### D2 — Explicit initial 30-second policy and rationale

Versioned file: `tests/benchmark/budget.json` (configuration, distinct from output `<out>/budget.json`). Proposed v1 fields:

| Field | Initial value / contract |
|---|---|
| `schema_version` | integer 1; reject unsupported/missing version |
| `policy_id` | `repeat-phpunit-operational-v1` |
| `scenario` | `dev/tests/integration/testsuite/M2tBenchmark/EnvironmentTest.php` |
| `scenario_sha256` | `e58c79135007f91507693564b17d94b14b7a176d81111d09f6aa74295d78c0db` |
| `fixture_sha` | `ef8cdede65028640094c534202baf8d237681074` |
| `metric` | `repeat.phpunit.seconds` (only supported metric for v1) |
| `limit_seconds` | decimal number 30; finite and strictly positive; reject boolean/string/null/NaN/Infinity |
| `opcache_cli` | string `1`, verified against actual measured bootstrap |
| `configured_runner` | `blacksmith-4vcpu-ubuntu-2404`, descriptive current runner, not a hardware-certification gate |
| `reference` | run IDs/attempts 42528505540/1, 42528920203/1, 42529275805/1; corresponding repeat seconds 19.170/22.565/21.249; runtime SHA and report URL |
| `rationale` | versioned prose and arithmetic below, including best-effort warning |

Operational derivation: maximum = 22.565 s; observed span = 22.565 − 19.170 = 3.395 s. Allow one additional full observed span above the slowest reference: 25.960 s. Round upward to the next **5-second operational boundary**, giving 30 s; the extra 4.040 s intentionally avoids millisecond-tight tuning on a tiny mixed-hardware reference. The 5-second granularity is a transparent engineering margin choice, not a statistically derived parameter. Headroom above maximum is 7.435 s (~32.95%). This favors avoiding incidental noise while still detecting a material ~one-third slowdown relative to the slowest observed value. A tighter 26 s would leave only about one observed span; an unexplained multiplier would hide rationale. A much larger unmeasured limit would weaken useful detection. Independent planning review must assess this trade-off before Apply.

Do not call the three observations a compatible hardware cohort, pooled certified sample or tail distribution. Reference values justify a provisional operational choice only. No P95/P99, confidence interval or promised false-positive rate. Current owner decision allows this limitation; do not reinstate advanced sampling as a gate. Existing local pressure/old-formatter results are not used in the arithmetic.

The runtime uses the explicit configured limit, not a recalculation from future reports or a hidden fallback. Limit changes require editing versioned configuration, bumping policy_id and documenting rationale/evidence in normal review. No env/dispatch threshold override, no automatic retry/rebaseline to turn failure green. Observed false positives may justify a later reviewed adjustment without blocking initial delivery.

### D3 — Scope matching and compatibility

Before expensive execution, validate policy and compare the benchmark source scenario digest and actual resolved fixture SHA to configured values. Pin the existing workflow `fixture_ref` default to the reference SHA (currently `main`), and describe that the guard is for this fixed fixture/OPcache1. Preserve input names/types/options; an explicit other fixture or OPcache0 gets a clear configuration mismatch rather than an invalid comparison or silent skip/pass. Both OPcache options remain syntactically supported for explicit configuration matching, but this initial policy intentionally guards only OPcache1. Do not add a costly run just to discover a predictable requested-mode mismatch; reject it before execution. Actual bootstrap mode is still validated after execution.

M2T SHA is reported, not required to equal baseline (the purpose is to detect changes). Available PHP/tool/runner image/basic CPU count remain existing metadata, with configured runner label read from policy/workflow, not new CPU/provider probes. No requirement to pin every service or add fingerprint capture. Missing optional existing diagnostics do not invalidate the metric. Original fixture XML contents are not exported; scenario digest and fixture SHA suffice for this bounded policy. Tests confirm configured identity, not certified all-input reproducibility.

### D4 — Strict valid evidence before arithmetic

Retain raw TSV and validate exact expected header `phase\tseconds\texit_code`, unique phases, finite nonnegative decimal seconds and integer phase statuses. Require existing applicable phase set for both commands (`image`, `vendor`, `lock_wait`, `services`, `snapshot`, `platform`, `database`, `install_config`, `phpunit`); accept existing additional phases such as prerequisites after validating their rows. A successful measurement needs zero phase statuses, complete passing JUnit with two tests/no errors/failures/skips, completed bootstrap, finite nonnegative bootstrap and JUnit durations, `cleanup=enabled` and requested/effective OPcache agreement. Reject missing, duplicate, malformed, negative, NaN/infinite, truncated or incomplete evidence, never clamp/default to zero. Missing child reports cannot become pass because a stored time exists.

Use decimal parsing/comparison from TSV text and configured number representation to avoid rounded decisions at 30.000/30.001; existing float-valued report fields may remain for compatibility, but do not re-round before evaluation. Format summaries to existing millisecond precision with explicit units. Compare `measured <= limit` inclusively. Signed delta is measured minus limit: negative headroom, zero at boundary, positive excess. Bootstrap/JUnit remain nested diagnostics. No first-versus-repeat values are substituted to rescue a missing repeat.

### D5 — Outcome/failure model and finalization

Output `budget.json` schema `m2t-benchmark-budget/v1` contains policy_id/config digest, outcome, reason code, scenario, metric, measured_seconds, limit_seconds, difference_seconds, first/repeat child statuses, available M2T/fixture/runner/configuration, and best-effort warning. Numeric metric/difference are null until valid evaluation; policy fields null if config cannot load. Additive machine-readable outcome names: `passed`, `performance_regression`, `functional_failure`, `infrastructure_failure`, `command_failure`, `invalid_measurement`, `invalid_configuration`. No value derived from an invalid report is called performance passed. All non-passed outcomes exit wrapper 1 (existing generic nonzero convention); native CLI status is unchanged and recorded exactly in runs.json/budget.json. No need to invent a new process exit-code family to distinguish causes; artifacts/summary own attribution.

Precedence: record child return immediately, before parsing reports. Nonzero child has priority over report/config/performance evaluation; where trustworthy phase evidence identifies failing PHPUnit/JUnit, classify functional_failure; failing preparation/export boundary is infrastructure_failure. If attribution cannot be proved, use command_failure with original status and unavailable phase rather than guessing. Parse/report errors are secondary diagnostics in this case, not replacement primary reason. On zero children, failed required evidence => invalid_measurement (or known export/probe IO infrastructure_failure), never performance verdict. Only full valid measurements reach pass/slow comparison. Invalid policy/identity fails preflight as invalid_configuration and never runs the benchmark; no invented child status. Unexpected evaluator exception => infrastructure_failure, sanitized reason and wrapper nonzero.

Move output/skeleton initialization and enclosing try/finally before prepare/metadata acquisition. Preserve partial results/summary/budget artifacts on early failures; if output directory is unwritable, clearly fail and still let workflow cleanup run. Write artifacts independently/best-effort so a budget/summary write failure does not prevent other native result preservation; do not swallow errors as success. Always fail on required artifact-writing errors. Summary includes outcome/reason, scenario, metric, measured/limit/difference or unavailable, policy version, configured runner and available metadata, with no secret/new environment dump. Preserve existing native logs, XML/TSV/bootstrap and existing metadata, plus nested timing warning. Never rewrite raw evidence to satisfy the guard.

### D6 — Workflow and cost preservation

Keep the existing single `Measure first and repeated execution` step invoking run.py; its nonzero status fails the benchmark job naturally. No `continue-on-error`, `|| true`, separate pass-marked step or guard bypass. Upload measurements and logs and Remove benchmark instance retain `if: always()` and independence from policy/guard validity. Same manual trigger, input names, contents:read, runner, concurrency, 35-minute operational timeout, credential scopes, retention, cleanup command and isolation. Only pin/describe default fixed fixture/guard mode; no new action/job/cache/dependency/permission or secret access.

Required CI obligations remain: full Python discovery, full `tests/run.sh` Bats (233 at delivered base), ShellCheck, runner image smoke, benchmark PHP syntax and Compose no-host-port render as in `.github/workflows/runner-image.yml`. Synthetic report integration plus static workflow invariants prove T2/T4/T5 without dispatching a real hosted job. A GitHub execution cannot be claimed tested here; report it NOT RUN and retain the owner cost constraint. Full applicable local gates are future Apply obligations, not authorization for a new manual benchmark. Original checkout/DDEV resources/credentials are not touched. No billing APIs/add-ons or quota estimates are needed to implement arithmetic.

### D7 — Rollout, documentation and rollback

Add `docs/benchmark/issue-1-performance-budget.md` in Apply documenting policy, current scenario/metric/runner/configuration, references, arithmetic, limitations, outcome table and versioned adjustment process. Link existing hosted/local reports without changing raw/historical conclusions. New simplified decision supersedes their old blocking interpretation, not their observations or caveats. Do not promote the old local data or invent missing identity.

Implement only after independent exact-plan review; validate cheap report fixtures first, then required final local gates, trace requirements to code/tests, strict validation and archive through the existing fresh Apply workflow. No new sampling required. Rollback removes scoped evaluator/config integration and restores report-only behavior through an explicit reviewed change; do not silently disable the guard or raise the limit in response to a failing candidate. Existing artifacts and runtime schemas remain readable. Issue #1 may be resolved only after actual simplified acceptance evidence and delivery, not by this planning comment.

## Risks / Trade-offs and architecture review

| Boundary / risk | Before → after / mitigation | Required evidence |
|---|---|---|
| Benchmark owns policy, runtime unchanged | Report-only wrapper → evaluator of existing repeat phase; no runtime command/schema coupling | Exact runtime/workflow diff review; existing gates preserved |
| Mixed hardware/cache noise | One explicit best-effort threshold; known 7.435 s headroom, no certified cohort claim | D2 review and docs; no advanced capture/test requirement |
| Wrong metric/overlap | One named repeat phase, not total/bootstrap/first | Boundary fixture with deliberately different diagnostic values |
| Missing/duplicate/nonfinite evidence passes | Strict parser and validity before arithmetic; null unavailable metric | T3 parser fixtures through actual wrapper, not mocked validator |
| Native failure hidden by parser/guard | Store status first; nonzero primary; secondary parse diagnostics retained | T4 child failure with malformed/slow timing |
| Artifacts or cleanup skipped on error | Outer finally and independent writes; unchanged always steps | T5 synthetic wrapper failures + workflow invariant check |
| Threshold silently relaxed | Versioned policy id/digest, strict config, no env override or tuning | Missing/invalid config and versioned adjustment tests/review |
| Drift in fixture/mode creates misleading comparison | Pin default fixture; fail explicit mismatch before native execution | Preflight mismatch fixture, actual OPcache test retained |
| Secrets/infrastructure scope expansion | No new identity probes, env/config dumps, credentials or processes | Scoped diff; existing secret paths not read by tests |

ARCHITECTURE OK for planned benchmark-only boundary; this is planner self-review, not independent approval. CI PERFORMANCE: DIAGNOSED report-only gap; operational policy is provisional by design, no speed benefit asserted. No prerequisite requires newly comparable allocations.

## Acceptance and proving test matrix

All new tests/gates below are planned, NOT RUN in this docs-only session. Reuse `report_test.py` patterns: import run.py/evaluator, temporary output and fake `subprocess.Popen` writing representative TSV/JUnit/bootstrap, mock only Docker/CLI observations. Exercise actual parser, evaluator, finalization and output formatting. No Magento/auth/source checkout or new test harness needed.

| Issue AC / scenario / concrete risk | Plan | Smallest proof / layer |
|---|---|---|
| AC1 scenario/metric/reference explicit | D1–D3/D7 | Config/schema/document consistency check plus reference run/value assertions; existing five Python tests retained |
| AC2 justified versioned limit | D2 | Config loader tests: v1/30 valid, missing/bool/nonpositive/nonfinite/unsupported config invalid; documented max/span/rounding arithmetic checked cheaply |
| AC3 T1 below/equal boundary | D4 | Pure evaluator tests at 29.999 and 30.000; summary/result measured/limit/delta |
| AC3 T2 above threshold, wrong metric trap | D1/D4 | 30.001 regression and nonzero actual-main mocked-CLI result; first/total/bootstrap/JUnit deliberately differ to prove only repeat phase is used |
| AC5 T3 absent/invalid/incomplete evidence | D4–D5 | Actual parser/wrapper fixture families: missing file/required phase, duplicate, malformed/header/status, negative/NaN/infinity, incomplete bootstrap/cleanup/JUnit; no false pass and raw evidence unchanged |
| AC5 T4 native functional failure precedence | D5 | Actual-main synthetic child status 2 with failed PHPUnit evidence plus excessive or malformed timing => functional_failure/recorded 2/nonzero; preparation status 69 => infrastructure_failure; absent reliable attribution => command_failure |
| AC4/6 T5 evidence after guard/evaluator failure | D5–D6 | Synthetic guard-regression/evaluator exception/preparation failure => native files retained, budget/summary partial, no fabricated repeat; verify workflow's upload/down always and measurement step not continue-on-error |
| AC1/5 fixed configuration | D3 | Wrong fixture/scenario digest or requested OPcache0 mismatch fails before child; existing measured-OPcache verification retained |
| AC4 actionable summary | D5 | Valid 31/30/+1 and invalid unavailable/null summary/JSON, policy/runner/scenario present, existing nested-phase warning retained |
| AC6 unchanged isolation/cleanup and CI obligations | D6 | Exact workflow/production diff; future full Python/Bats/ShellCheck/image smoke/PHP syntax/no-port commands unchanged |

Focused feedback in the exclusive issue checkout: `python3 -m unittest discover -s tests/benchmark -p '*_test.py'`. Fixtures/output use Python temporary directories under `/tmp/opencode` (TMPDIR), no shared Docker resources. Final required suites are the exact commands already in runner-image.yml; `tests/run.sh` builds test/runner images and mounts this issue checkout read-only at `/code`, not the original application. Keep current suite/discovery/assertions, no extra exhaustive Cartesian matrix or weakened checks. If setup fails twice without progress, diagnose rather than retry blindly. No hosted benchmark is an acceptance gate for this arithmetic/report change.

Automated implementation verifier: NOT RUN; installed OpenSpec 1.16.1 has no verifier command and no implementation exists. Fresh Apply must maintain scenario → code → test evidence and strictly validate/archive only after passing applicable gates. Independent plan review is next; no routine owner approval question remains.
