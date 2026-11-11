# Tasks

## 1. Generic exec Git boundary

- [ ] 1.1 Extend `cmd_exec.sh` to validate/map an in-scope alternate `GIT_INDEX_FILE` through existing `--git` mounts, preserving original defaults and Git write authority; verify temporary-index, external-path, symlink, read-only and linked-worktree cases in `tests/cli/exec.bats` and disposable `tests/live/exec.sh`.
- [ ] 1.2 Document the manual Git-aware GrumPHP command and its default copy/read-only vs explicit `--write --git` limitations in README and `skills/m2t-integration-tests/SKILL.md`; verify the examples and help are consistent with the CLI tests.

## 2. Opt-in hook lifecycle

- [ ] 2.1 Add a host-side `hooks install` / `hooks uninstall` command with effective hook-path resolution, no-clobber creation, exact managed-file idempotence/removal and explicit `--shared` acknowledgement; verify occupied hooks, symlinks, external `core.hooksPath`, repeat setup, edited hook, linked worktree and path-with-spaces cases with disposable Git repositories in a new `tests/cli/hooks.bats`.
- [ ] 2.2 Generate a pre-commit hook that resolves the invoking project at runtime and calls `exec --git` with selected Composer dir/consumer options, passing stdin/argv/status without stage/commit automation; verify successful and failing real `git commit` (including linked worktree, staged/unstaged file, and identity) with disposable Git + Docker fixture in `tests/live/hooks.sh`.
- [ ] 2.3 Document hook opt-in, shared-scope warning, existing hook manual composition, non-destructive removal, writable consumer policy and normal `git commit` in README/skill/help; verify the documented commands against the hook Bats and live fixture.

## 3. Coverage capability and final integration

- [ ] 3.1 Add opt-in `--require-coverage-driver` preflight for managed hooks (test actual PHP coverage capability in the selected final image), preserve gate status/streams, and document custom `M2T_RUNNER_IMAGE` with enabled Xdebug/PCOV without disabling a task; verify no-driver rejection and coverage-capable execution with a controlled disposable fixture, including a noncoverage project without this option.
- [ ] 3.2 Verify risk-based matrix in `planning-evidence.md` with `tests/run.sh` and isolated `tests/live/exec.sh` / `tests/live/hooks.sh`, `tests/image-smoke.sh`, ShellCheck and strict OpenSpec validation; record exact results and limitations, with no Magento services or consumer checkout writes. Preserve prior `test`/`unit`/`graphql` behavior.

## Workflow follow-up

- After Apply, archive the validated change on the feature branch and verify synchronized live specs and archived artifacts before PR preparation.
