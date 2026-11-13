# Tasks

## 1. Strict runner-only preflight

- [ ] 1.1 Track selector *presence* in global `cli.sh` and exec option parsing separately from selector value; dispatch exact `php -v` only when neither selector nor authority/coverage flag was supplied, before project resolution. Verify `tests/cli/exec.bats` negative cases for `--worktree=`, `--worktree ''`, `--composer-dir=`, `--composer-dir ''`, other flags, extra argv and unknown commands, showing full path or usage error rather than runner-only execution.
- [ ] 1.2 Run the eligible preflight using the existing runner image checks and isolated Docker tool semantics without source/vendor/Git/auth mounts or volumes; verify Bats stub arguments and real Docker execution from both a Composer project and a directory outside any project, including missing cache/auth.
- [ ] 1.3 Report omitted phases and applicable timed image/tool/cleanup stages without printing credentials or argv, preserve native stdout/stderr/status and interrupt cleanup, and verify Bats plus the focused real-Docker fixture including concurrent full execution.
- [ ] 1.4 Update README and `skills/m2t-integration-tests/SKILL.md` with exact eligibility, full-path fallback and access limitations; verify examples match tested CLI behavior.

## 2. Integration and comparative evidence

- [ ] 2.1 Preserve project-dependent `composer validate`, GrumPHP and `--write`/`--git`/coverage pathways using the existing CLI and real-Docker fixtures; run `tests/run.sh` and `tests/live/exec.sh` with prerequisite checks for Docker/image/toolchain and record results or explicit environment blocker.
- [ ] 2.2 Collect comparable baseline/candidate cold and warm wall and per-stage times (same image, Docker host, workload/cache conditions) without attributing the unverified >120s report; record any missing samples, observed benefit/cost and rollback in the implementation handoff.

## Workflow follow-up

- After implementation verification and strict validation, archive and sync this delta on the issue branch under the normal OpenSpec workflow; inspect archived and live specs before PR preparation.
