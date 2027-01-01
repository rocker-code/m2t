# Tasks

## 1. Selection and guidance

- [x] 1.1 Confirm the final [#126 contract](https://github.com/rocker-code/m2t/issues/126), reviewed policies, dependency commits and producer binding against the design before implementation. Record parity or reconcile material differences.
- [x] 1.2 Add `soap` dispatch and project-free help; share the narrow API parser and `project.py` target checks. Cover the S3 selection row in CLI Bats and rerun REST, help, init and GraphQL selection tests.
- [x] 1.3 Document the signature, tracked prerequisites, grant, example, diagnostics, private logs and scoped recovery in the installed skill and `docs/wiki/{Commands,Daily-use,Agents}.md`. Compare installed and checkout help without a TTY and run `agent_guidance_test.py`.

## 2. Runtime, authority and evidence

- [x] 2.1 Generalize the disposable API path through `cmd_graphql.sh`, lock acquisition, synchronization and disposal. Verify collision refusal, digest drift, mixed-suite ownership, interrupt handling, bounded recovery and peer preservation in CLI Bats and `rest_lifecycle_test.py`.
- [x] 2.2 Bind the effective SOAP XML, native bootstrap, runtime, scoped integration and service readiness. Test supported XML generations, missing extension, insecure configuration, conflicting overrides, bearer isolation and ACL behavior in runner Bats. Keep REST readiness and signed denial tests passing.
- [x] 2.3 Guard native adapter choice, token source, WSDL bytes and operation transport. Test approved SOAP 1.2 binding, permission denial, missing operation, hostile references, redirect, timeout, cache and fault handling with controlled runner inputs. Verify no request reaches a second destination.
- [x] 2.4 Bind fresh SOAP observations, process and JUnit to the private receipt. Extend `output_capture.sh`, `cli.sh` and `logs.py`. Verify S2/S3 diagnostics, assertion vs execution failure, safe export, capture errors, log isolation and first failure through cleanup in CLI and runner Bats.
- [x] 2.5 Verify `tests/image-smoke.sh` on all selected runners and installed parity via `package_test.py`, `distribution_test.py` and `bootstrap_test.py`. If packaged inventory changes, regenerate both embedded scripts and verify historical inventories and invalid archive rejection.

## 3. Live execution and reporting

- [x] 3.1 Extend `tests/live/native-suites.py` for the literal SOAP method, permission and guarded local S2 control. Verify control scope and restoration in `tests/installer/matrix_test.py`. After preflight, prove S1 with candidate init and the documented CLI on each pin and S2 on a separate disposable copy, followed by a clean retry. Record actual counts and denial evidence before enabling checks or the report row.
- [x] 3.2 Extend functional role selection in `image_catalog.py`, evidence and recovery in `matrix_cell.py`, validation in `matrix_gate.py` and the existing `runner-image.yml` axis. Exercise V3, all eighteen checks, trust and release boundaries in matrix, workflow authorization and image publication tests. Document exact settings, counts, reproduction and recovery in `CONTRIBUTING.md`, `docs/wiki/Magento-Matrix.md` and the skill's `compatibility.md`.
- [x] 3.3 Add `matrix_soap` to all 16 site catalogs and regenerate affected offline outputs. Extend `tests/site/matrix_report_test.py` and `render_test.py` to prove README and site agreement with six real suites, prior layouts and existing growth coverage. Check accessibility, narrow screens and RTL.

## 4. Integrated checks

- [ ] 4.1 Reproduce all three SOAP cells through `matrix_cell.py` against the candidate catalog. Reconcile receipt, actual selection, counts, runtime, v1 result, cleanup and source state. Exercise shared REST and GraphQL paths and record equivalent cold/warm measurements and residual risks.
- [ ] 4.2 After focused checks, run `tests/run.sh`, Python `*_test.py` discovery for `tests/installer`, `tests/benchmark` and `tests/site`, and applicable shell, image, Compose and security checks. Record candidate, environment, verification state and evidence for each obligation.

## Acceptance and evidence

Execution evidence is pending. Record each row's selection, revision, result and verified evidence ID or check link in the delivery handoff. Retain private reports locally.

| ID | Criterion and risk | Tasks and consumer | Focused proof before broader checks |
| --- | --- | --- | --- |
| S1 | P03/P07/P12 real execution | 2.2–2.4, 3.1, 4.1; native test and cell | `init --json` then design example on 2.4.7-p10, 2.4.8-p5, 2.4.9. Verify active adapter, uncached bound WSDL, `customerGroupRepositoryV1Save`, returned ID and stored values, exact 1/4, both reports, runtime and disposal. |
| S1 authority | P02/P10 access | 2.2–2.3; bootstrap, helper and native client | Prove one group leaf, unrelated protected denial and absence of access without grant. Refuse extra grants, inherited credentials, alternate adapters, unsafe bearer settings and substituted WSDL or operation address. |
| S2 | P03/P04/P09 diagnosis | 2.3–2.4, 3.1; CLI and native harness | Request the broken local WSDL through the selected test. Require actionable WSDL error, nonzero, no passing evidence, cleanup, restoration and clean retry. Contrast with transport error and matching assertion failure in focused tests. |
| S3 selection | P04/P11 usability | 1.2–1.3; help, parser, `project.py` | Exercise a different project file, module path, spaces, exact datasets and current edits. Reject missing, unknown, linked, excluded, wrapper, GraphQL and override inputs before provisioning. |
| S3 evidence | P03/P05/P10 false success or leaks | 2.4; reports, logs and capture | Exercise empty, skipped, malformed, stale, duplicate, incomplete, mismatched, hidden, nonzero/pass and missing exchange proof. Test export races, synthetic sensitive headers and payloads, inherited state and offline log selection across worktrees. |
| Recovery | P01/P02/P06/P08/P09 shared lifecycle | 2.1, 4.1; locks, lifecycle, functional store | Interrupt setup, execution and disposal. Refuse unverified ownership or live resources. Compare clean and modified source, index and status. Check concurrent peer data, generated files and results survive; repeat without inherited group or credential state. |
| Compatibility | P03/P06/P07 regression | 2.1–2.5, 4.1; installed CLI, REST, GraphQL | Preserve REST 1/6, R2 JSON negative, scoped denial, receipts and recovery. Rerun `tests/{cli,runner}/rest.bats`, GraphQL command, identity and hygiene, lifecycle and log tests. Verify installed help, runtime selection and image contents. |
| V3 | P03/P07/P09 independent checks | 3.2; matrix and workflow | Simulate wrong observed PHP in one SOAP cell. Require actionable expected runtime, zero-count error, two independent peers and blocked aggregate. Reject wrong service set, cross-suite receipt, replay, cancellation and expired proof. Preserve the fifteen other checks and cap nine. |
| S1/V3 site | P03/P04/P05/P10 accurate public claims | 3.3; `matrix_report.py`, `results.py` | Check 18 cells across all locales against one trusted main snapshot, including failed, error, unavailable, cancelled, running, seven-day stale and offline states. Verify no raw output or private paths. |

## Preflight record

Reviewed `AGENTS.md`, `docs/wiki/Engineering-Principles.md`, `CONTRIBUTING.md`, `docs/wiki/Magento-Matrix.md`, `tests/run.sh` and `.github/workflows/runner-image.yml` at `4b3f67ced889809b47ee37841c1bc9fc8ee44a3d`. Compare installed development policies against the planning handoff. `worktree.sh` and E2E depend on v1 discovery; GraphQL assumes persistence. `m2t-effective-phpunit.php` restricts REST INI to timezone. `package_test.py` asserts `dispose-rest`. `matrix_gate.py` requires cache only for GraphQL and REST; `render_test.py` currently supplies SOAP as a simulated future row. Preserve existing assertions and use the focused samples above. No regional defaults change.

Before expensive runs verify actual discovery, physical tools and dependency versions against locks, Linux amd64, candidate CLI and catalog, matching XML and bootstrap, isolated HOME and disposable daemon, actual read-only mount and tenant ownership. Use fresh detached fixture copies at the design pin with verified checksums and only the intended selection edit. Verify group and tax class prerequisites, disposable credential state and rollback ownership. Stop on uncertain ownership or divergent inputs. Never use the reference checkout for execution.

Record comparable baseline and candidate revisions, toolchain, cache state, setup, PHPUnit wall and case times, teardown, service footprint, contention and summary bytes. Separate queue time and runner-minutes when available. Mark small samples provisional; preserve full discovery and required checks.

## Workflow follow-up

- Verify against the completed change, validate strictly, archive, inspect synchronized specs and update the changelog. Commit delivery and verify mandatory local proofs on exact clean final HEAD.
- Require independent final review, trusted `test`, eighteen native checks and `Magento compatibility` on the candidate. Record check links and remaining uncertainty. Keep release approval and installed verification separate.
