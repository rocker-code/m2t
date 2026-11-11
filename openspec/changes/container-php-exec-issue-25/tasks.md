# Tasks

## 1. CLI and project boundary

- [ ] 1.1 Add `exec` dispatch/options and generic project/Composer discovery without changing integration/GraphQL resolver; verify root/src/custom directory, nested CWD, explicit `--worktree`, ambiguous/traversal/empty argv cases with focused `tests/cli/` Bats.
- [ ] 1.2 Build a literal argv, stdin/TTY and exit/signal one-shot command path; verify spaces/metacharacters and nonzero statuses in Bats plus a real Docker pipe/interrupt smoke.

## 2. Source and Git authority

- [ ] 2.1 Create disposable isolated source copy and explicit writable bind, overlay immutable/empty vendor, mask `.git` when Git is not authorized, enforce caller UID/GID and cleanup; use the same Composer-directory-mapped runtime exclusions as the builder, and verify before/after content/index/modes plus root/src mode-000 secrets and retained templates with Bats and disposable Docker smoke.
- [ ] 2.2 Resolve verified gitdir/common-dir and configure in-container Git context for `--git`; prove ordinary and linked worktree (including external common-dir and whitespace path), staged/unstaged reads, isolated Git-index write rejection, and explicit `--write --git` write in temporary Git repositories.

## 3. Dependency and credential boundary

- [ ] 3.1 Reuse image and implement generic vendor classification without changing legacy key/builder semantics: cache only a complete, compatible non-path entry whose build inputs are covered; build fresh disposable self-contained vendor for every `path` invocation and for non-path install scripts/plugins or uncertain local inputs unless fully fingerprinted, rechecking applicable mutable inputs before `--write` launch. Verify simple locked project reuse and lock/image invalidation, same-project path-package edit with unchanged json/lock, distinct projects with matching json/lock and different path contents, a non-path script that reads a locally edited file, incomplete install and vendor symlink safety using focused `tests/cli/vendor.bats`/runner cases and small offline Docker fixtures.
- [ ] 3.2 Map the existing catalog anchored to project root and selected Composer directory for both vendor-build rsync and unreadable-input preflight, without changing legacy snapshot behavior; verify mode-000 root `auth.json`, `app/etc/env.php`, `/.env` and corresponding `src/` files are never read or copied, while `env.php.template` and other versioned inputs remain present in builder and isolated copy (`tests/runner/snapshot.bats`-style fixture plus real Docker).
- [ ] 3.3 Keep Composer auth exclusive to preparation; verify public no-credential build, private synthetic auth isolation, environment inspection, missing Docker/home/socket mounts and preparation failure status with focused Bats and `tests/live/no-credentials.sh`-style Docker evidence.

## 4. Progress and consumer documentation

- [ ] 4.1 Add safe live stage output for project/image/vendor/source/Git/tool/result/cleanup on both TTY and piped non-TTY; verify before-completion progress, streams, duration, failure stage, no echoed argv/auth and original exit with `tests/cli/progress.bats` and real Docker smoke.
- [ ] 4.2 Update `m2t --help`, `README.md` and `skills/m2t-integration-tests/SKILL.md` with root/src/custom examples and trust/access warnings; verify documented invocations match CLI help and existing skill remains installed.

## 5. Final integration gates

- [ ] 5.1 Run focused suites as each group lands, then `tests/run.sh` (all runner+CLI Bats), `tests/image-smoke.sh <built-image>`, shellcheck where available, and the targeted live Docker examples; record commands, image digest, behavior and any skipped environment-dependent checks without claiming them passed.
- [ ] 5.2 Verify unchanged `test`/`graphql` source/permissions and cache key with existing Bats and applicable regression smoke; run `openspec validate container-php-exec-issue-25 --strict --no-interactive` and record a requirement → code → proving test matrix.

## Workflow follow-up

- After all implementation and verification gates, archive this change on the feature branch and inspect synchronized live specs before opening the issue PR.
