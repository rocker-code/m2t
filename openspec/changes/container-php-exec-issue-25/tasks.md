# Tasks

## 1. CLI and project boundary

- [ ] 1.1 Add `exec` dispatch/options and generic project/Composer discovery without changing integration/GraphQL resolver; verify root/src/custom directory, nested CWD, explicit `--worktree`, ambiguous/traversal/empty argv cases with focused `tests/cli/` Bats.
- [ ] 1.2 Build a literal argv, stdin/TTY and exit/signal one-shot command path; verify spaces/metacharacters and nonzero statuses in Bats plus a real Docker pipe/interrupt smoke.

## 2. Source and Git authority

- [ ] 2.1 Create disposable isolated source copy and explicit writable bind, overlay immutable/empty vendor, mask `.git` when Git is not authorized, enforce caller UID/GID and cleanup; verify before/after content/index/modes and failed preparation in Bats plus disposable Docker smoke.
- [ ] 2.2 Resolve verified gitdir/common-dir and configure in-container Git context for `--git`; prove ordinary and linked worktree (including external common-dir and whitespace path), staged/unstaged reads, isolated Git-index write rejection, and explicit `--write --git` write in temporary Git repositories.

## 3. Dependency and credential boundary

- [ ] 3.1 Reuse image and implement generic locked vendor identity/build and skip-without-lock behavior without changing legacy key/builder semantics; verify compatible reuse, changed lock/image, path repositories and incomplete install with focused `tests/cli/vendor.bats`/runner cases and a public Composer Docker fixture.
- [ ] 3.2 Keep Composer auth exclusive to preparation and exclude known runtime secrets from snapshot; verify public no-credential build, private synthetic auth isolation, environment inspection, missing Docker/home/socket mounts and preparation failure status with focused Bats and `tests/live/no-credentials.sh`-style Docker evidence.

## 4. Progress and consumer documentation

- [ ] 4.1 Add safe live stage output for project/image/vendor/source/Git/tool/result/cleanup on both TTY and piped non-TTY; verify before-completion progress, streams, duration, failure stage, no echoed argv/auth and original exit with `tests/cli/progress.bats` and real Docker smoke.
- [ ] 4.2 Update `m2t --help`, `README.md` and `skills/m2t-integration-tests/SKILL.md` with root/src/custom examples and trust/access warnings; verify documented invocations match CLI help and existing skill remains installed.

## 5. Final integration gates

- [ ] 5.1 Run focused suites as each group lands, then `tests/run.sh` (all runner+CLI Bats), `tests/image-smoke.sh <built-image>`, shellcheck where available, and the targeted live Docker examples; record commands, image digest, behavior and any skipped environment-dependent checks without claiming them passed.
- [ ] 5.2 Verify unchanged `test`/`graphql` source/permissions and cache key with existing Bats and applicable regression smoke; run `openspec validate container-php-exec-issue-25 --strict --no-interactive` and record a requirement → code → proving test matrix.

## Workflow follow-up

- After all implementation and verification gates, archive this change on the feature branch and inspect synchronized live specs before opening the issue PR.
