# Tasks

## 1. CLI and project inputs

- [ ] 1.1 Compare the [recorded contract](https://github.com/rocker-code/m2t/issues/125) with the design before wiring jobs. Verify the policy and fixture pins below and record parity or reconcile differences.
- [ ] 1.2 Add dispatch, contextual help and literal REST selection in `cli.sh`, `cmd_graphql.sh` and `project.py`. Cover project and module tests, exclusions, filenames with spaces, exact filters and refusal paths in `tests/cli/rest.bats`. Rerun help, init and GraphQL command tests for unchanged v1 discovery.
- [ ] 1.3 Document the native example, required inputs, permission, failure guidance and private evidence in `docs/wiki/Commands.md`, `Daily-use.md`, `Agents.md` and `skills/m2t-integration-tests/SKILL.md`. Check project-free help and `tests/installer/agent_guidance_test.py`.

## 2. Functional execution and evidence

- [ ] 2.1 Share functional preparation with a fresh owned job per REST execution. Bind the snapshot and verified runtime to the selection. Test input drift, isolation, quiescence, bounded cleanup on every exit, interruption and retry with CLI and runner Bats; rerun GraphQL identity, lifecycle and snapshot tests.
- [ ] 2.2 Implement private REST XML, bounded REST readiness and same-process native bootstrap with restricted OAuth. In `tests/runner/rest.bats` verify effective constants, installed ACL, no-grant default, invalid permissions, wrong adapter, unsafe endpoints and misleading readiness responses. Confirm denial of unrelated access in the live R1 sample.
- [ ] 2.3 Execute the file or literal method and validate current private JUnit, execution receipt, export and final status. Exercise R2/R3 process conflicts, interruption, capture and export failures in CLI and runner tests. Extend `tests/cli/logs.bats` for REST identity and worktree isolation. Check summaries and exported evidence with synthetic sensitive data.
- [ ] 2.4 Check packaged and checkout CLI behavior and runner image contents with `tests/installer/package_test.py`, `distribution_test.py`, `bootstrap_test.py` and `tests/image-smoke.sh`. Preserve historical inventories and regenerate and verify both embedded distribution scripts if their inputs change.

## 3. Live proof and shared reporting

- [ ] 3.1 Extend `tests/live/native-suites.py` and `tests/installer/matrix_test.py` with the exact native selection, literal filter, ACL and guarded R2 control. After preflight run the candidate init and REST example in each disposable fixture. Verify R1 on all three patches before enabling the registry or public row. Confirm the R2 assertion, restoration and passing retry.
- [ ] 3.2 Extend `matrix_cell.py`, image role selection, `matrix_gate.py` and `.github/workflows/runner-image.yml`. Verify all fifteen jobs, R2 through the same failing cell path, V3, cleanup retry, trusted triggers, release boundaries and rejection of missing or replayed evidence in matrix, workflow authorization and image publication tests. Update `CONTRIBUTING.md`, `docs/wiki/Magento-Matrix.md` and the skill's `compatibility.md` with per-patch paths, settings, counts and reproduction.
- [ ] 3.3 Add `matrix_rest` in all 16 `scripts/site` catalogs and regenerate offline outputs. Extend `tests/site/matrix_report_test.py` and `render_test.py` for current five-suite data, earlier layouts and seven-suite growth. Check the README image, accessible table, localized states, narrow screens and RTL identifiers against the same snapshot.

## 4. Integrated checks

- [ ] 4.1 Reproduce the three REST cells with `tests/live/matrix_cell.py` and the candidate catalog. Reconcile observed versions, selection, assertions, exit, v1 record and owned cleanup. Record comparable cold/warm dependency runs, elapsed setup, execution and teardown, service footprint, contention and summary bytes; identify uncertainty and regressions.
- [ ] 4.2 After focused samples pass, run `tests/run.sh`, Python `*_test.py` discovery for `tests/installer`, `tests/benchmark` and `tests/site`, plus applicable shell, image, Compose and security checks. Record revisions, evidence IDs, results and remaining risks. Check source and Git integrity after success and failure.

## Acceptance and evidence

All execution proofs are pending. Record each row's result, selection, candidate, environment, evidence ID and verification state in the delivery handoff. Reuse matching evidence and retain raw reports privately.

| ID | Criterion and risk | Task and consumer | Focused proof before broad checks |
| --- | --- | --- | --- |
| R1 | P03/P07 real REST execution | 2.2, 3.1, 4.1; native case and `matrix_cell.py` | Run `init --json` then the design example on 2.4.7-p10, 2.4.8-p5 and 2.4.9. Check mounted store, runtime, active adapter, same-response HTTP 400 and JSON `message`, exact identity, 1 case / 6 assertions and cleanup. |
| R1 permissions | P02/P10 bounded access | 2.2; effective XML, bootstrap and native helper | Verify only `Magento_Customer::group`, unrelated protected access denied, omission gives no protected grants, no unrestricted retry, redirects or developer endpoints. |
| R2 | P03/P06 genuine assertion | 2.3, 3.1–3.2; native harness and cell | Change only the REST expectation at line 270 in a detached copy. Require the intended JSON assertion, exit 1 and `failed` on that cell. Verify exact restoration including interrupt handling, then clean success. |
| R3 selection | P04/P11/P12 usable native target | 1.2–1.3; CLI, project selection and guides | Run a different project file and filtered dataset. Refuse missing, linked, excluded, unknown and bypass targets. Confirm no-TTY help, empty-selection correction, no fallback and unchanged init. |
| R3 evidence | P03/P05/P10 truthful private output | 2.3; JUnit, `output_capture.sh`, `logs.py` | Check missing, empty, skipped, stale, malformed, duplicate, partial, wrong case and nonzero/pass conflicts. Test log loss, report races, sensitive headers and payloads; verify no green result or exposure. |
| R1 recovery | P01/P02/P06/P08/P09 disposal | 2.1, 4.1; functional jobs and `cmd_down.sh` | Repeat after an edit. Interrupt preparation, execution and cleanup. Preserve live REST and GraphQL peers, refuse uncertain ownership and verify no inherited group or leaked mutable resources. Compare clean and modified checkout hashes, index and status. |
| R1 distribution | P06/P07 installed parity | 2.4; `scripts/distribution.py`, installer and updater | Compare installed help and input handling, runner availability and image identity; exercise prior package inventories and invalid archive rejection. |
| V3 | P03/P07/P09 independent jobs | 3.2; cell, gate and workflow | Simulate a mismatched observed runtime in one REST job. Check corrective guidance, independent peers, failed aggregate and rejection of an older success. Keep twelve prior proofs, cap of nine and fork restrictions. |
| R1/V3 reporting | P03/P04/P05/P10 public claims | 3.3; shared gate, `matrix_report.py` and `results.py` | Verify fifteen cells in all locales, a single trusted main source, failed/error/absent/cancelled states, seven-day staleness, offline fallback and no private data. |

## Preflight record

Reviewed `AGENTS.md`, `docs/wiki/Engineering-Principles.md`, `CONTRIBUTING.md`, `tests/run.sh`, `docs/wiki/Magento-Matrix.md` and `.github/workflows/runner-image.yml` at `ff74e6393a4ae333e53d4f657714f807b08d9b81`. Compare installed `develop` policy at Apply (SHA-256 prefixes: `SKILL.md` d1fc961adbec, `references/AI_WORKFLOW.md` 50142a593217, `WORKTREES.md` 0455e9416c68, `TEST_STRATEGY.md` 7e70d9e977c0, `CI_PERFORMANCE.md` 5d94fc5f845a).

Before expensive runs verify discovery, test and bootstrap files, Linux amd64, physical runner binaries, extensions and installed versions against the lock, candidate CLI and catalog, actual read-only mount, isolated HOME and disposable daemon. Use fresh detached copies of fixture `0216215efa40e9216d97b117c570850beca24b7b` with verified checksums and the matching configuration from the design. Verify group creation prerequisites, tax class 3, ACL, matching database, rollback authority and cleanup before testing. Never mutate the reference checkout. Stop on divergent inputs or uncertain ownership.

`worktree.sh` and E2E consume v1 project selection. GraphQL assumes persistent functional state and its own XML, probe and cleanup. REST needs a separate disposable job. `native-suites.py` assumes a regex filter, `matrix_gate.py` currently requires cache only for GraphQL, and `render_test.py` simulates REST as a future row. Exercise these boundaries before full suites. No regional defaults change.

## Workflow follow-up

- After native verification, strict validation and archive, inspect synchronized specs and update the changelog. Commit the completed delivery and repeat and verify mandatory local proofs on the exact clean final HEAD.
- Require independent final review and trusted hosted results on that revision: `test`, fifteen native jobs and `Magento compatibility`. Record exact job links, timings and unresolved assumptions. Preserve release authorization and independent installed verification.
