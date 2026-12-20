# Tasks

## 1. Diagnose resources without granting cleanup authority

- [x] 1.1 Separate observed categories from probe/metadata/liveness uncertainty in `cmd_doctor.sh`. Preserve read-only lock probing, distinguish free/held/unavailable/error, and add category-specific explanations and redacted references. Extend `tests/cli/doctor.bats` for T1–T3 and T5 below.
- [x] 1.2 Aggregate `resources` separately from `selected-resources`. Validate ownership before selecting, keep unattributable uncertainty fail-closed, and preserve the overall summary and exit policy. Extend `tests/cli/doctor.bats` for T3, T4 and T6, including failed inventory in a selected checkout.
- [x] 1.3 Update the doctor subsection of `skills/m2t-integration-tests/SKILL.md` with the separate results and documented correlation (source/filter, full private identity, C ordering, representative row and retry if changed). Confirm the documented exit behavior and local-only lookup against T4–T6.

## 2. Verify the integrated CLI behavior

- [x] 2.1 Run the focused doctor and adjacent cleanup regression tests, then the repository-required Bash lint and CLI/runner suite as described below. Record exact candidate commands/results and requirement-to-code-to-test evidence; do not substitute the baseline for passing candidate tests. Run strict OpenSpec validation on the active change.

## Baseline and planning handoff

- Repository/issue: `rocker-code/m2t` [#52](https://github.com/rocker-code/m2t/issues/52), branch `issue-52-doctor-resources`, base `9b3f01de98b3c188d3f42c33a36302b8851ad926`. Issue and comments refreshed 2026-11-21; the workflow timing comment had no product decisions. Discovery verified #36/#37 closed and their changes in the base ancestry, with no linked candidate PR or blocking dependency. The related consumer issue is context only.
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

- Independent review of `7abaeb1c7e95cb63938b05c6d1b7e4936b294779`, relayed on 2026-11-21, requested explicit selected propagation and practical correlation. Producer inspection in `scripts/compose/{instance,graphql}.yaml`, `scripts/lib/cmd_unit.sh`, `scripts/lib/vendor.sh:m2t_vendor_build`, and `scripts/lib/cmd_exec.sh:m2t_exec_identity_start,m2t_exec_volume` (all under `skills/m2t-integration-tests/`, unchanged from base) confirms that dedicated caches are shared, a vendor build can mount the selection even with no worktree label, and the exec namespace is derived from the state directory, not the selected worktree. The revised contract follows those distinctions without new ownership rules. Sorted source ordinals solve multi-resource correlation without leaking a Docker identifier. Independent reviewer reported main baseline `tests/run.sh tests/cli/doctor.bats` 14/14 and `bash tests/live/doctor.sh` passed; these were not re-run by the planner and are not candidate evidence.
- Correlation design check, 2026-11-21T20:15:59Z: a shell-only model fed the same three synthetic `identity|reason` rows in two different orders through `LC_ALL=C sort -t '|' -k1,1`, then emitted only ordinal/reason for nonhealthy rows. Both inputs yielded `instance-volume #2: free lock; liveness unknown` and `instance-volume #3: lock unavailable`, with no synthetic identifiers in the output; the healthy first row still consumed ordinal 1. This checked the ordering rule only, without Docker or candidate production code.
- Independent re-review of `2cb30c5e758308021cd726307e9cd0c13df36534` on 2026-11-21 clarified that validated private IDs may determine order but must not appear on either stream, and that the broad instance-volume probe must remain trustworthy before excluding a dedicated cache failure from selected uncertainty.

## Acceptance evidence matrix

See the implementation verification below for candidate results.

| Issue | Requirement and risk | Plan / proving test |
| --- | --- | --- |
| T1 | Observed stopped + free remains visible; neither is proof of idle or safe deletion | 1.1; extend doctor Bats with a valid exited instance and a free read-only fixture lock; assert separate observation/reason, unknown liveness and no changes to the fixture |
| T2 | Running containers and confirmed contention remain active/busy | 1.1; retain existing running inventory and held-lock cases, plus existing unit/vendor running case; validate report category and unchanged lock |
| T3 | Missing, unsafe/inaccessible or failed lock, malformed/conflicting metadata and injected data cannot imply active, empty, unrelated or cleanable | 1.1/1.2; extend missing-lock, conflicting-owner and hostile-metadata cases. Inject non-contention lock failure (not busy), a malformed framed row/control input, and sentinel text. Selected owner or unproved owner: global and selected `UNKNOWN`, `FAIL`/78 and no leaks; a failed instance/unit listing must produce both `UNKNOWN`, not an omitted selected line. |
| T4 | Uncertainty reliably scoped to A does not taint B; ambiguous ownership does not prove separation | 1.2; prove both selection A and B against the same stopped/free or missing-lock input. Repeat for A's **volume-only** instance: valid canonical A + complete relevant inventory makes B `OK`; the corresponding unresolved/noncanonical or conflicting origin makes B `UNKNOWN`. A separate failed worktree-bearing probe overrides the otherwise healthy B result even with a valid foreign row. All global `UNKNOWN` cases retain summary `FAIL`, exit 78. |
| T5 | Dedicated shared-cache failure, uncertain vendor-build, and uncertain exec ancestry do not have identical attribution | 1.1/1.2; with otherwise conclusive B, failed shared-cache listing gives global `UNKNOWN` / B `OK` only if the broad instance-volume listing remains trustworthy. Use a dual-labeled volume to verify broad ownership validation still runs; a failed or untrustworthy broad listing gives B `UNKNOWN`. Failed, malformed or unresolved vendor-build and failed/malformed exec references each give global and B `UNKNOWN`. Assert `FAIL`/78 for all, category-specific reasons, and no false empty list or unattached claim. Retain positive checks for both exited job kinds, reusable cache and valid unattached exec volume; valid vendor observations remain global. |
| T5 (correlation) | References remain usable and redacted with multiple resources | 1.1/1.3; stub multiple same-source resources with different private identities, including a healthy row not itself reported and at least two distinct findings. Reverse Docker row order and assert unchanged ordinal-to-reason mapping against the documented C-sorted local lookup across **all** rows; verify fixed group anchor priority with a second row for an instance in another source. Check neither stream leaks any native identifier/path/sentinel; failed or untrustworthy identities produce only a probe reference. |
| T6 | Inside/explicit/outside checkout, real CLI status and read-only boundary | 1.2/2.1; extend existing CLI tests for implicit and explicit selection, outside global output, summary/exit (keep 64/65/78 and healthy 0), and assert the Docker log only contains expected read probes, no state created and prepared lock bytes unchanged. Do not use real host resources for this proof. |

## Validation and environment

- From the reserved checkout, authoritative focused harness: `tests/run.sh tests/cli/doctor.bats tests/cli/help.bats tests/cli/status.bats tests/cli/gc.bats tests/cli/exec.bats`. Final broad gate: `tests/run.sh`; Bash ShellCheck as defined by `.github/workflows/runner-image.yml`. The harness builds Docker images and mounts the exact checkout at `/code`; do not run it against a shared operator daemon under the no-mutation restriction. Use approved isolated CI/daemon for Docker-backed gates and report any unrun required gate, not a pass. No Magento services, workstation credentials, application data or operator locks are needed.
- `tests/cli/helpers.bash`'s temporary layout/HOME/state, logging Docker stub and read-only lock fixtures own the focused test data. `tests/live/doctor.sh` is a complementary fixture-mutating smoke, **not** a read-only host command: `bash tests/live/doctor.sh m2t-test:dev` is optional only on an independently authorized isolated daemon with the fixture image already present; it is not needed to exercise the #52 matrix or a substitute for the required suite. Planning did not execute either Docker-backed command.
- Planning used the repository `AGENTS.md` and test/workflow policy in `my-ai-skills` package `42eb306d29d2f89d4e9c0fde5d12a282bcacb0c4`: `protocol/{AI_WORKFLOW,INCREMENTAL_DELIVERY,TEST_STRATEGY,WORKTREES}.md`. No change to shared defaults, framework contracts, test harness, or cleanup paths; `status`/`gc`/`exec` regressions run as unchanged neighbors.

## Workflow follow-up

- The coordinator arranges independent plan review at the exact committed proposal revision before handing off the writer reservation to fresh Apply. Preserve the reservation until that explicit handoff.
- After candidate verification, sync and archive only this validated delta through the established OpenSpec workflow.

## Implementation verification

OpenSpec 2.1.1 does not provide an automated implementation verifier. Behavioral verification used the real `bin/m2t doctor` CLI and the following mapping, with unchanged neighboring cleanup commands:

| Scenarios | Implementation | Proof in `tests/cli/doctor.bats` |
| --- | --- | --- |
| T1–T2 | Instance observations and `m2t_doctor_lock` distinguish free, held and running | Free-lock, held-lock, and running/stopped jobs cases; lock contents and metadata unchanged |
| T3–T4 | Instance/ownership grouping across sources, canonical-worktree validation and separate outcomes | Unsafe/missing/error locks, failed worktree probes, foreign/A/B selection, conflicting and unresolved origins |
| T5 | Independent cache, vendor-build and exec-reference probes; C-sorted private inventory identities | Dual-labeled volume, broad-list failure and ambiguous IDs, stopped and transitional jobs, failed/malformed exec references, redaction and stable ordinals |
| T6 | Global essential failure still returns 78, no selected conclusion outside Magento, read-only probe allowlist | Explicit/implicit/outside selections, invalid usage and worktree, missing daemon, and fixture/lock checks |

Pre-archive checks in the reserved checkout: `tests/run.sh tests/cli/doctor.bats tests/cli/help.bats tests/cli/status.bats tests/cli/gc.bats tests/cli/exec.bats` passed 63/63; `tests/run.sh` passed 307/307; CI's Bash ShellCheck selection and options passed with ShellCheck 0.11.0; `bash tests/live/doctor.sh` confirmed the isolated live fixtures were unchanged and identifiers were not disclosed. Strict validation: `openspec validate fix-doctor-resource-diagnostics --strict`. Final clean-commit evidence is tracked outside the commit.
