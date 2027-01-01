# Tasks

## 1. Contract and preflight

- [ ] 1.1 Compare [#124](https://github.com/rocker-code/m2t/issues/124) with the design's signature, input, output and failure examples before wiring jobs. Recheck the policy and fixture pins below; record parity or reconcile changes before proceeding.
- [ ] 1.2 Implement contextual help, dispatch and literal selection in `cli.sh` and `project.py`. Add CLI Bats cases for default, renamed suite, rejection and project-free help; rerun `help.bats` and `init.bats` to verify unchanged v1 behavior. Document prerequisites, scope and the example in English usage and `skills/m2t-integration-tests/SKILL.md`; check `agent_guidance_test.py`.

## 2. Service-free runner and result

- [ ] 2.1 Share the locked PHP workspace lifecycle with Unit, keeping Static-specific selection, snapshot verification and cleanup separate. Extend CLI and runner tests for current edits, dependency failure, signal recovery, workspace contention and source preservation; rerun both `unit.bats` suites and `environment-lock.bats`.
- [ ] 2.2 Add the runner's native list preflight, installed tool and extension checks, and exact PHPUnit invocation. In `tests/runner/static.bats` prove the requested file reaches the rule and reject filtered, empty, competing or unsafe inputs. Verify native XML handling across the pinned generations.
- [ ] 2.3 Reconcile process, JUnit, private execution, optional fresh export and finalization. Test contradictory signals, stale and skipped evidence, export collisions, interruption and failing cleanup. Extend `logs.bats` for Static IDs and worktree isolation; check bounded stderr and private capture using synthetic sensitive output.
- [ ] 2.4 Verify packaged and source help and runner availability with installer distribution/package tests. Preserve earlier package inventories and run generation checks if embedded scripts change.

## 3. Native proof, checks and reporting

- [ ] 3.1 Extend `tests/live/native-suites.py` and its focused `tests/installer/matrix_test.py` cases with the exact Static selection, report contract and disposable S2 control. Record the controlled failure, restoration and passing rerun. Prove S1 on each pin through candidate init and Static before enabling the row; keep private evidence separate from compatibility artifacts.
- [ ] 3.2 Extend `matrix_cell.py`, `matrix_gate.py` and `runner-image.yml` together. Verify twelve unique jobs, runner-only Static receipts, bounded owned cleanup on every outcome, V3, retry/replay handling and unchanged trust and release boundaries with matrix, workflow authorization and image publication tests. Update `CONTRIBUTING.md`, `docs/wiki/Magento-Matrix.md` and the skill's compatibility guide with names, tool differences, evidence limits and reproduction.
- [ ] 3.3 Add the Static label to all 16 catalogs and regenerate offline site outputs. Exercise the shared registry in `tests/site/matrix_report_test.py` and `render_test.py` for twelve cells, mixed and missing results, stale proof and growth to seven suites. Verify README/site agreement, safe links, accessible labels and RTL layout; keep unrelated nine-task and image counts intact.

## 4. Integration checks

- [ ] 4.1 Reproduce the three Static cells on disposable environments using the candidate catalog and `tests/live/matrix_cell.py`. Confirm the actual fixture, mounted source, observed runtime, private selection, counts, cleanup and v1 outcomes. Record elapsed setup, execution and teardown, a comparable cold/warm sample, output size and service footprint. State any remaining assumptions.
- [ ] 4.2 Run the focused samples below before the broad regression checks. Record revisions, outcomes, measured costs and evidence references. Run `tests/run.sh` and the installer, benchmark and site `*_test.py` discovery suites, plus applicable workflow shell, image and configuration checks. Verify no unintended checkout or packaging changes.

## Acceptance and evidence

All execution evidence is pending at proposal time. Record results by ID in the delivery handoff, including proof IDs and exact hosted run/job links. A stub, synthetic XML or a successful process alone cannot satisfy a live check.

| ID | Acceptance / risk | Implementation boundary | Proving sample |
| --- | --- | --- | --- |
| S1 | P03/P07 native execution | 2.2, 3.1, 4.1; installed tools and pinned stores | Candidate `init --json` then `static` on `StoreDimensionProvider.php` for each design row; verify exact patch, runner, PHP, Composer, PHPUnit, native class/method and 1/1. |
| S2 | P03/P06 real violation | 2.3, 3.1; native fixture and JUnit | Remove the sole strict declaration in a disposable copy. Require exit 1, expected failure with exact file and rule, unchanged caller source, guarded restoration and successful retry. |
| S3a | P04/P11/P12 selection | 1.2, 2.2; CLI and runner Bats | Literal spaced names and paths, no-TTY help, unknown or ambiguous suite, missing file or tools, unsafe path, effective exclusion, empty list and snapshot drift. |
| S3b | P03/P05/P10 false success or disclosure | 2.3; report, output and log tests | Valid, zero, skipped, malformed, stale, duplicate, wrong identity, assertion mismatch and nonzero/pass conflict. Exercise log/export failures, no overwrite and secret-free summaries. |
| S3c | P01/P02/P06/P08/P09 reuse and recovery | 2.1, 2.4, 4.1; lifecycle and package consumers | Repeat after an uncommitted edit, interrupt one selection, preserve a peer and rerun Unit. Compare status, index and file hashes before/after; check no application service starts. |
| V3 | P03/P07/P09/P10 isolated mismatch | 3.2; matrix cell, gate and workflow tests | Inject a wrong observed PHP version into one Static cell. Require actionable failure, two independent peers, blocked aggregate and no green from a previous attempt. Preserve nine baseline checks, fork restrictions and independent installed proof. |
| S1/V3 | P03/P04/P05 public evidence | 3.3; site and README | Verify one current main snapshot, localized Static row, unavailable offline, failure and seven-day freshness transitions without raw diagnostics. |

## Preflight record

Reviewed `AGENTS.md`, `docs/wiki/Engineering-Principles.md`, `CONTRIBUTING.md`, `tests/run.sh`, `docs/wiki/Magento-Matrix.md` and `.github/workflows/runner-image.yml` at `cc00703de880b79204e1ea2d31c24622fd7ec130`. Recheck installed `develop` policy at Apply (SHA-256 prefixes: `SKILL.md` d1fc961adbec, `references/AI_WORKFLOW.md` 50142a593217, `WORKTREES.md` 0455e9416c68, `TEST_STRATEGY.md` 7e70d9e977c0, `CI_PERFORMANCE.md` 5d94fc5f845a).

Before expensive tests, confirm test discovery and executable paths, Linux amd64, candidate runner identity and actual mounted checkout. Use fresh owned work directories, isolated HOME and disposable Docker daemons for matrix reproduction. Verify the design's fixture SHA, matching app, lock, template, dump checksums, native test, list helpers and target. Compare installed manifests with the lock and verify the actual binaries, extensions and bootstrap in the runner. Use only synthetic credentials. Abort on drift or uncertain cleanup authority. No new project defaults: `project.py` selection fields also feed `worktree.sh` and E2E inputs; `logs.py`, package inventories, the gate and both renderers consume shared contracts.

## Workflow follow-up

- After review, native verification, strict validation and archive, inspect synchronized specs and update the changelog. Repeat required local proofs on the exact final clean commit and verify the evidence.
- Require independent review and authorized hosted verification on that revision: `test`, all twelve native jobs and `Magento compatibility`. Preserve release authorization and installed-consumer checks. Record actual costs and outstanding risks; publication uses trusted main evidence only.
