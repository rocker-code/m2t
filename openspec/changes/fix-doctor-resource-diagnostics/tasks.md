# Tasks

## 1. Diagnose resources without granting cleanup authority

- [ ] 1.1 Separate observed categories from probe/metadata/liveness uncertainty in `cmd_doctor.sh`. Preserve read-only lock probing, distinguish free/held/unavailable/error, and add category-specific explanations and redacted references. Extend `tests/cli/doctor.bats` for T1–T3 and T5 below.
- [ ] 1.2 Aggregate `resources` separately from `selected-resources`. Validate ownership before selecting, keep unattributable uncertainty fail-closed, and preserve the overall summary and exit policy. Extend `tests/cli/doctor.bats` for T3, T4 and T6, including failed inventory in a selected checkout.
- [ ] 1.3 Update the doctor subsection of `skills/m2t-integration-tests/SKILL.md` with the separate results, the meaning of report-local references and a safe read-only investigation path. Confirm the documented exit behavior and no-cleanup assurance against T4 and T6.

## 2. Verify the integrated CLI behavior

- [ ] 2.1 Run the focused doctor and adjacent cleanup regression tests, then the repository-required Bash lint and CLI/runner suite as described below. Record exact candidate commands/results and requirement-to-code-to-test evidence; do not substitute the baseline for passing candidate tests. Run strict OpenSpec validation on the active change.

## Baseline and planning handoff

- Repository/issue: `rocker-code/m2t` [#52](https://github.com/rocker-code/m2t/issues/52), branch `issue-52-doctor-resources`, base `9b3f01de98b3c188d3f42c33a36302b8851ad926`. Issue and comments refreshed 2026-11-21; the workflow timing comment had no product decisions. Discovery verified #36/#37 closed and their changes in the base ancestry, with no linked candidate PR or blocking dependency. Rancho #471 is context only.
- Reproduced 2026-11-21T20:08:01Z at base: from an isolated `mktemp` root, invoke `<issue-worktree>/bin/m2t --worktree "$b" doctor` once per case with two minimal Magento layout fixtures `a`/`b`, `HOME` and `XDG_STATE_HOME` under the same scratch directory, `M2T_RUNNER_IMAGE=stub:fixture`, and Bash-exported `docker`/`flock` stubs. Docker answers Compose/version/image probes successfully, returns empty lists for other well-known probes and rejects unmatched commands without delegation. Use a precreated throwaway lock for the free/held cases and remove only that fixture for the missing case; mock `flock` success for free and nonblocking conflict for held. No real Docker commands or operator state used.

  | Isolated input (selection B) | Base global / selected / summary / exit | Base cause in `cmd_doctor.sh` |
  | --- | --- | --- |
  | Empty complete lists | OK / OK / OK / 0 | Observed empty |
  | A's exited instance container, free or missing lock | UNKNOWN / UNKNOWN / FAIL / 78 | Lock helper returns 1 or 2; both hit L87; L160 inherits global |
  | A's exited instance container, held lock | OK / OK / OK / 0 | L83–85 records one busy instance |
  | A's instance volume only, free lock | UNKNOWN / UNKNOWN / FAIL / 78 | L70 records the volume-only owner; L87 adds uncertainty even without a container |
  | A's exited unit job / exited vendor-build with no worktree field (separate runs) | UNKNOWN / UNKNOWN / FAIL / 78 | L102 / L114 each independently adds uncertainty |
  | Same owner labeled A and B across container/volume | UNKNOWN / UNKNOWN / FAIL / 78 | L67–68 invalidates the second origin |
  | Failed instance network listing | UNKNOWN / no selected line / FAIL / 78 | L30 and L39–41 return early |
  | Valid exec volume with malformed container-reference response | UNKNOWN / UNKNOWN / FAIL / 78 | L146–147 adds uncertainty |

  This local/stub baseline does not determine what caused the original 2026-11-21 operator incident. It shows independent failure branches, not a single `flock` root cause.

## Acceptance evidence matrix

All candidate results below are pending implementation.

| Issue | Requirement and risk | Plan / proving test |
| --- | --- | --- |
| T1 | Observed stopped + free remains visible; neither is proof of idle or safe deletion | 1.1; extend doctor Bats with a valid exited instance and a free read-only fixture lock; assert separate observation/reason, unknown liveness and no changes to the fixture |
| T2 | Running containers and confirmed contention remain active/busy | 1.1; retain existing running inventory and held-lock cases, plus existing unit/vendor running case; validate report category and unchanged lock |
| T3 | Missing, unsafe/inaccessible or failed lock, malformed/conflicting metadata and injected data cannot imply active, empty, unrelated or cleanable | 1.1/1.2; extend missing-lock, conflicting-owner and hostile-metadata cases; inject non-contention lock failure, an ambiguous/malformed record with framing/control input, and sentinel text; assert report-local reason/action, selected `UNKNOWN` where impact is not excluded, and no leaked bytes |
| T4 | Uncertainty reliably scoped to A does not taint B; ambiguous ownership does not prove separation | 1.2; two canonical fixtures, prove both selection A and B on the same stopped/free or missing-lock input; B `OK` with global `UNKNOWN`, summary `FAIL`, exit 78; cover a contradictory or unresolved origin that still makes B unknown |
| T5 | Known stopped unit/vendor-build, transitional state, volume-only instance, reusable cache, unattached exec volume, failed/malformed inventory or volume references are not interchangeable | 1.1/1.2; reuse doctor stub for both exited job kinds (valid terminated rows do not create generic failure, vendor-build remains global only), a representative potentially-active state, and residual instance volume and exec-reference cases; assert category-specific unknown for a failed list and failed/malformed references, not an empty list |
| T6 | Inside/explicit/outside checkout, real CLI status and read-only boundary | 1.2/2.1; extend existing CLI tests for implicit and explicit selection, outside global output, summary/exit (keep 64/65/78 and healthy 0), and assert the Docker log only contains expected read probes, no state created and prepared lock bytes unchanged. Do not use real host resources for this proof. |

## Validation and environment

- From the reserved checkout, authoritative focused harness: `tests/run.sh tests/cli/doctor.bats tests/cli/help.bats tests/cli/status.bats tests/cli/gc.bats tests/cli/exec.bats`. Final broad gate: `tests/run.sh`; Bash ShellCheck as defined by `.github/workflows/runner-image.yml`. The harness builds Docker images and mounts the exact checkout at `/code`; do not run it against a shared operator daemon under the no-mutation restriction. Use approved isolated CI/daemon for Docker-backed gates and report any unrun required gate, not a pass. No Magento services, workstation credentials, application data or operator locks are needed.
- `tests/cli/helpers.bash`'s temporary layout/HOME/state, logging Docker stub and read-only lock fixtures own the focused test data. `tests/live/doctor.sh` is a complementary fixture-mutating smoke, **not** a read-only host command: `bash tests/live/doctor.sh m2t-test:dev` is optional only on an independently authorized isolated daemon with the fixture image already present; it is not needed to exercise the #52 matrix or a substitute for the required suite. Planning did not execute either Docker-backed command.
- Planning used the repository `AGENTS.md` and test/workflow policy in `my-ai-skills` package `42eb306d29d2f89d4e9c0fde5d12a282bcacb0c4`: `protocol/{AI_WORKFLOW,INCREMENTAL_DELIVERY,TEST_STRATEGY,WORKTREES}.md`. No change to shared defaults, framework contracts, test harness, or cleanup paths; `status`/`gc`/`exec` regressions run as unchanged neighbors.

## Workflow follow-up

- The coordinator arranges independent plan review at the exact committed proposal revision before handing off the writer reservation to fresh Apply. Preserve the reservation until that explicit handoff.
- After candidate verification, sync and archive only this validated delta through the established OpenSpec workflow.
