# Tasks

## 1. Strict runner-only preflight

- [x] 1.1 Reuse global `M2T_WORKTREE_GIVEN` (#37) and track `--composer-dir` *presence* separately from value in exec parsing; dispatch exact `php -v` only when neither selector nor authority/coverage flag was supplied, before project resolution. Verify `tests/cli/exec.bats` negative cases for `--worktree=`, `--worktree ''`, `--composer-dir=`, `--composer-dir ''`, other flags, extra argv and unknown commands, showing full path or usage error rather than runner-only execution.
- [x] 1.2 Run the eligible preflight after Docker daemon and `m2t_exec_identity_start` checks with existing image, invocation labels, CID file, isolated HOME, UID/GID, stdin/TTY and verified-ID cleanup; choose working directory valid without `/project`, and make no source/vendor/Git/auth mounts, disposable volumes or vendor-cache locks. Verify Bats stub arguments and real Docker execution from both a Composer project and a directory outside any project, including missing cache/auth.
- [x] 1.3 Preserve bounded #36 orphan reconciliation and its uncertain/active-resource protections, per-invocation receipt/lock and original error/signal precedence; test fast-path recovery of a proven orphan versus ambiguous/referenced resources, collision/unverified CID, nonzero tool/cleanup, interruption and concurrent full execution in Bats and the focused real-Docker fixture. Report omitted phases and applicable timed image/tool/cleanup stages without printing credentials or argv.
- [x] 1.4 Update README and `skills/m2t-integration-tests/SKILL.md` with exact eligibility, full-path fallback and access limitations; verify examples match tested CLI behavior.

## 2. Integration and comparative evidence

- [x] 2.1 Preserve project-dependent `composer validate`, GrumPHP and `--write`/`--git`/coverage pathways using the existing CLI and real-Docker fixtures; run `tests/run.sh` and `tests/live/exec.sh` with prerequisite checks for Docker/image/toolchain and record results or explicit environment blocker.
- [x] 2.2 Collect comparable integrated `c96800f` baseline/candidate cold and warm wall and per-stage times (same image, Docker host, workload/cache conditions), separating bounded recovery/identity overhead from source/vendor savings without attributing the unverified >120s report; record any missing samples, observed benefit/cost and rollback in the implementation handoff.

## Workflow follow-up

- After implementation verification and strict validation, archive and sync this delta on the issue branch under the normal OpenSpec workflow; inspect archived and live specs before PR preparation.
