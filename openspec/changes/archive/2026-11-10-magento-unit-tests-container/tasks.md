# Tasks

> Project names, local paths and test identifiers are anonymized where applicable.

## 1. CLI selection and unit bootstrap

- [x] 1.1 Add `unit` dispatch and argument validation (src-relative paths, `--worktree`, unit `--config`, `--junit`, PHPUnit argv and reserved option conflicts) without changing existing test/graphql dispatch; verify focused `tests/cli/unit.bats` cases for quoting, filters, missing/escaping paths and absent config, plus existing `tests/cli/help.bats`.
- [x] 1.2 Add the unit runner using `dev/tests/unit/phpunit.xml.dist` by default, real Magento bootstrap and platform check; verify `tests/runner/unit.bats` covers config resolution, filtered selection and no database/install invocation.
- [x] 1.3 Document the unit CLI contract, default config, exit statuses and input path rules in CLI help and README; verify examples against `m2t --help` and CLI documentation tests.

## 2. Disposable service-free isolation and dependency reuse

- [x] 2.1 Add per-invocation container/snapshot orchestration with read-only `/src`, read-only compatible vendor, writable disposable `/app`, no integration Compose/services or Docker socket, and invocation-specific cleanup on normal return and signals; verify fresh-source, concurrent-two-worktree, permissions/index and cleanup scenarios in focused Bats and a Docker smoke script.
- [x] 2.2 Reuse `vendor.sh` cache key/locks/isolated builder and extend only the unit-specific cache-hit progress needed; verify existing `tests/cli/vendor.bats`, new unit cold/hit/lock-change/credential-failure cases and no Composer auth in the unit process.
- [x] 2.3 Reuse snapshot runtime-secret exclusions while retaining versioned unit code (including Magento paths), and provide writable unit scratch; verify unreadable required input, mode-600 excluded secret, edited/untracked code and snapshot refresh in focused runner/live tests without modifying source worktree.
- [x] 2.4 Document snapshot ownership/permissions, isolated report behavior and targeted SIGKILL orphan recovery in README/`skills/m2t-integration-tests/SKILL.md`; verify referenced commands and labels against the implementation.

## 3. Live output and truthful results

- [x] 3.1 Stream native PHPUnit stdout/stderr and emit host/runner stage start/result, duration and cleanup lines by default without TTY or verbose; verify ordered non-TTY partial-output and delayed failure in `tests/cli/unit.bats`/`tests/runner/unit.bats` while preserving exit code and credential redaction.
- [x] 3.2 Generate a fresh private JUnit receipt and reject empty or skipped-only executable selection when PHPUnit returns zero, preserving nonzero PHPUnit status; export only requested JUnit from the current invocation; verify passing, assertion failure, empty filter, skipped-only, missing report and requested report-on-failure cases in focused tests.
- [x] 3.3 Update help/README/agent guidance with live progress, zero-selection semantics, report destination and limits; verify documentation examples and non-TTY assertions.

## 4. Cross-boundary verification

- [x] 4.1 Run focused suites (`tests/run.sh tests/cli/unit.bats tests/runner/unit.bats`) then full repository-required Bats (`tests/run.sh`) and `tests/image-smoke.sh`; record actual outputs and do not claim skipped checks passed.
- [x] 4.2 On an isolated Docker sandbox with Composer auth, execute the pinned fixture `OrderCommandTest.php` and filtered repeat on two worktrees, recording app SHA/dirty state, image ID, vendor key cold/hit, positive test count, no service startup, original worktree/index/mode before/after and native stdout/status; if prerequisites are unavailable, report the exact missing proof rather than claim live validation.
- [x] 4.3 Run official implementation verification where supported and `openspec validate magento-unit-tests-container --strict`, compare each scenario against code/tests and reconcile merge conflicts with #25 only after its actual changes are available; document any changed contract in a newly reviewed and validated revision before continuing.

## Workflow follow-up

- After all implementation and test gates pass, archive the change on this feature branch using the official OpenSpec archive command, inspect synchronized live specs and archived artifacts, then prepare the issue PR. No archive, Apply or PR work occurs in this planning session.
