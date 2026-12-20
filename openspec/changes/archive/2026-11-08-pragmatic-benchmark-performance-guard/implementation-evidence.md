# Apply verification evidence

Pinned approved plan: `694c74664263205321f2bcd44a55e1b95a0c7059`.
Independent approval: issue #1 comment 6728256288; coordination strict/approval:
6728261998. Fresh Apply verified exact clean HEAD, merged PR22 prerequisite,
current issue body/decisions and exclusive registry owner before writing.
Official `openspec status`/`instructions apply` used schema `spec-driven`.

## Scenario → implementation → executed proof

| Obligation | Implementation | Executed proving evidence |
|---|---|---|
| AC1/2 versioned scenario/metric/limit/rationale | `tests/benchmark/budget.json`, `budget.py:load_policy/validate_configuration`; policy guide | `BudgetTest.test_versioned_policy_reference_arithmetic_and_identity`, invalid config family; default/policy/digest match; old reports unchanged |
| T1/T2 decimal ≤30 / >30, single repeat metric | `budget.py:evaluate`; `run.py` evaluates repeat TSV only after both valid commands | `test_decimal_inclusive_boundary_without_rounding`; actual-main 29.999/30.000/30.001/31 fixtures with distinct first/bootstrap/JUnit/wall diagnostics; 31/30/+1 summary |
| T3 missing/malformed/nonfinite/negative/duplicate/incomplete evidence | `run.py:phase_rows/timing_result/junit_result`, bootstrap/cleanup/OPcache validation | Real parser/main timing, JUnit/bootstrap and missing-report fixture families; no performance verdict; raw evidence unchanged |
| Fixed configuration before work | `budget.py:validate_configuration`; `run.py` preflight | Pure fixture/scenario/mode mismatch tests and actual-main OPcache mismatch: zero prepare/child calls |
| Available runner diagnostics are descriptive, not hidden gates | `run.py:optional_metadata` | Actual-main missing optional PHP diagnostic still passes valid metric; unavailable field omitted and diagnostic retained |
| T4 original failure/status first, report error secondary | `run.py:command_failure`, capture immediately after wait; reject phase names colliding with native fields; explicit unknown attribution | Actual-main child2 failing PHPUnit with slow/broken timing; preparation phase69; unknown76; original statuses retained and repeat absent; reserved-name regression is RED on51c749a and GREEN after fix |
| T5 evaluator/early prepare/storage failures | Outer try/finally, independent artifact writes, raw bootstrap export; drain/wait on log-sink error | Actual-main evaluator/prepare/budget-write fixtures preserve available results/native files; log-sink failure retains functional status2; missing measurements null |
| AC4 actionable outcomes and evidence | `budget_summary`, additive `budget.json`, exact native statuses in `runs.json` | Summary/result assertions, nullable invalid metrics, policy/scenario/runner, no overlapping phase sum |
| AC6 workflow preserves upload/down/nonzero | Existing single command and two independent `always()` steps unchanged; only approved input descriptions/default change | Static test; parsed YAML semantic equality to pinned base except those three fields; harmless pass/fail measure→upload/down command graph with stubs (NOT Actions execution) |
| Existing real reports remain usable | Strict parser preserves legacy output types/float aggregation after validity checks | Read-only replay of six commands from three historical pairs: original and candidate parser dicts equal; all repeat times pass 30s; per-input before/after byte hashes unchanged; NOT new baseline |
| Runtime/toolchain/CI/isolation preserved | No runtime, image, Compose, Bats/discovery or required CI command changes | Exact scoped diff; 17 concrete runner-image payload hashes match checkout and Git blobs at delivered runtime3655d40; 101 frozen test-input file hashes match final source |

Existing five Python tests remain: four original concerns unchanged, and the
real-parser clock-invalid test extended to assert the new return/outcome contract
instead of an uncaught exception, retaining raw log/TSV/status assertions.
No scenario, assertion, discovery selection or suite was removed for speed.

## Actual gates

Private evidence root: `/tmp/opencode/issue1-guard-review-evidence`.
`final-gates.json` records exact commands, UTC boundaries, checkout HEAD,
test-input manifest digest, statuses and log paths/hashes. `tested-inputs.json`
pins file bytes; later commit binding must verify those same bytes, not claim
these pre-commit runs were executed at a future commit. Source checkout is the
exclusive issue worktree, mounted read-only at `/code` for Bats. External
docker-run shim adds network-none/cap-drop-ALL; no home/agent/socket mounts.
Builds use only existing supported dependency registry access.

| Gate | Result |
|---|---|
| `python3 -m unittest discover -s tests/benchmark -p '*_test.py'` | PASS, 18 tests (5 existing + 13 added); injected storage failures expected |
| `tests/run.sh` | PASS, full233 Bats, no failure/skip; all consumed Bats/runtime/image input bytes unchanged throughout this run |
| Exact unchanged CI ShellCheck command/exclusions/file set | PASS |
| `tests/image-smoke.sh m2t-runner:dev` | PASS |
| Existing runner-container `php -l /benchmark/EnvironmentTest.php` | PASS |
| Existing Compose config/no-host-port command | PASS |
| Read-only historical replay / YAML + harmless workflow command graph | PASS; no remote upload/execution claimed |
| `git diff --check`; unchanged runtime/CI commands/historical reports | PASS |
| `openspec validate pragmatic-benchmark-performance-guard --strict` | PASS before archive |
| Official `openspec archive pragmatic-benchmark-performance-guard --yes` | PASS; 11/11 tasks complete, new live spec with 7 requirements; no skip/no-validate flags |
| `openspec validate --all --strict`; archive/live inspection | PASS; approved proposal/design/delta/planning metadata byte-identical to694c746; live purpose/7 requirement blocks equal approved delta |
| Automated implementation verifier | NOT RUN: OpenSpec1.16.1 has no verifier command; manual matrix above substitutes evidence, not a fictitious CLI result |
| New hosted benchmark or heavy Magento run | NOT RUN / not required or authorized; three prior dispatches exhausted |

No new performance benefit, certified cohort/statistical calibration or live
guard execution is asserted. Initial30s is the independently approved operational
engineering choice. Mixed hardware/cache noise and historical limitations remain
explicit. First offline replay exposed legacy float-representation drift;
preserving the original float sum fixed compatibility before successful replay.
Attempts and injected failures are recorded privately in `attempts.md`.

## Preservation / self-review

CI-performance lightweight review: report-only → bounded arithmetic/report
guard; no setup, selection, cache, workload, service, action/job, permission or
runner-minute expansion. Old functional/OPcache/bootstrap proof is retained and
the new parser/precedence paths get cheap local fixtures. BENEFIT N/A (not an
optimization); operational reference remains provisional. Native failure and
unavailable attribution never become a performance verdict. Guard rollback or
threshold changes require explicit versioned review, not automatic retry/tuning.
This is implementer self-review, not an independent PR audit.

No original checkout/DDEV/source/credential read or lifecycle action, new clone,
manual dispatch/retry, paid feature, billing/add-on or infrastructure change.
Normal short required PR CI only remains permitted; stop/report any cost/quota
signal. Billing itself is unknown, not certified zero. Worktree, private raw
historical artifacts and local evidence are retained; no cleanup/discard/merge,
tag/release/deploy or manual issue closure is authorized in this session.
