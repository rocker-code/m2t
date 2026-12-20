# Design

## Context

See proposal.md for motivation and `specs/magento-unit-execution/spec.md` for the contract. At base `1a8155e1113c78e2e2e33148e764f339d6c580be`, `cli.sh` dispatches `test`/`graphql` but not `unit`; `worktree.sh` locates the existing `src/` Magento root; `image.sh` and `vendor.sh` already provide a PHP 8.4 image and lock+image-keyed read-only vendor volume. `m2t-sync` copies the read-only `/src` into a writable `/app` without host runtime secrets. The existing Compose files start database/search/broker services, which are unnecessary for unit tests. The consumer unit XML at `src/dev/tests/unit/phpunit.xml.dist` uses `./framework/bootstrap.php` and PHPUnit 10; the real bootstrap loads `app/autoload.php`, not a Magento installation.

## Goals / Non-Goals

**Goals:** A service-free invocation with an independently disposable code snapshot per run; retain shared vendor cache locks and Magento unit bootstrap. Reuse current logging, exit codes and source-secret exclusion behavior. Prefer targeted tests over a full Magento suite.

**Non-Goals:** No generic tool executor, checkout-write mode, Git mounting or installed Magento, no change to integration/GraphQL Compose lifecycle, persistent run-history schema or CI job selection. A unit test that intentionally needs a DB is not made into an integration test by this command.

## Decisions

### 1. Dedicated unit dispatch, not #25's generic exec

Add `cmd_unit.sh` to the existing Bash dispatch and a narrowly scoped `m2t-unit` runner. Retain `m2t_select_worktree`, `m2t_ensure_runner_image`, `m2t_ensure_vendor` and stage functions, without importing any #25 design or making its future `exec` a prerequisite. Restrict the command to the current Magento `src/` layout. Distinguish command-specific `--config`/`--junit` from PHPUnit options and preserve argv boundaries; validate paths after snapshot against the source root (including symlink escapes), not by string prefix alone. For unit `--config`, accept a file relative to `dev/tests/unit` (default `phpunit.xml.dist`); reject paths escaping the isolated source. If `--filter` is passed to PHPUnit, its value must remain an option value, not become a path/glob. Reserve/validate `-c`, `--configuration`, `--bootstrap` and `--log-junit` so a second, conflicting XML, bootstrap or JUnit destination cannot evade the configured unit bootstrap/empty-discovery proof; permit other supported PHPUnit argv options without `eval` or a shell. Existing `m2t_expand_test_args` and `m2t_phpunit_takes_value` can be reused or safely factored, preserving integration behavior.

Alternatives: depend on #25 `exec` (unmerged, generic permission/Git contracts add coupling), or invoke integration `m2t-run` (installs Magento/DB) — both rejected.

### 2. Disposable container instead of a persistent service stack

Create a uniquely named per-invocation runner container with `--network none`, read-only bind at `/src`, a disposable writable `/app` (anonymous volume removed with the container), and the existing keyed vendor volume mounted read-only under `/app/src/vendor`. Use the already-supported nested-volume snapshot layout. Run `m2t-sync` inside it as root, then PHPUnit as the image's unprivileged `m2t` user with the unit XML and its `dev/tests/unit/framework/bootstrap.php`. Keep existing runtime-secret exclusions and stale-copy deletion; for unit scope do not exclude versioned `app/code/Magento` trees as integration does. Provide writable `dev/tests/unit/tmp`/PHPUnit cache and other unit outputs in the disposable snapshot; no host directory is mounted writable. Never use Compose `instance.yaml`/`graphql.yaml`, Magento installer or an integration service. On normal return and handled signals stop the selected invocation's process/container and remove only its owned anonymous volumes; use a unique name/label and document recovery for abrupt SIGKILL (inspect labeled orphan, never mass-delete active runs). Verify the snapshot mechanism against a fresh worktree before coding more broadly.

Alternatives: keep a unit Compose instance (unnecessary lifecycle/resources), mount the checkout directly (missing mountpoints, accidental writes), or create a persistent per-worktree snapshot (stale state and cross-run contention). Disposable copying spends a small fixed cost; no measured performance promise is made.

### 3. Vendor, result and report boundary

Retain `m2t_ensure_vendor` locks across the PHPUnit run and existing key (hashes of composer.json/lock plus runner image ID). Announce a cache hit explicitly (current helper only logs build/wait). The vendor builder remains the only container receiving `COMPOSER_AUTH`; never forward that variable or a host auth path to PHPUnit. For a final `m2t-unit` process, run offline and without host Docker socket. Check platform with existing `m2t_check_platform` before PHPUnit. Run from `/app/src/dev/tests/unit` with `-c phpunit.xml.dist` or explicit validated XML; do not use integration's `auto_prepend_file`/database installers. Always create a private in-container per-run JUnit file to verify an executable test occurred (`tests - skipped - incomplete` conservatively; zero or missing/unreadable evidence after PHPUnit exit 0 is not a pass). Guard against a skipped-only and filter-empty selection; preserve PHPUnit nonzero status as primary. Export JUnit to a host path only with `--junit` and only from this container's fresh report, including failing PHPUnit runs when produced. Native stdout/stderr is streamed; never buffer it to implement observability. Existing code 64 covers invalid/empty selection, 70 missing vendor credentials, 76 platform mismatch, 78 setup/config; report export errors must be visible, not silently claim an exported report. Do not surface credentials or raw environment in stage lines.

Alternatives: infer success from PHPUnit exit zero (false positives with empty filter), or parse the human summary (format varies); both rejected. Persistent `m2t runs` currently identifies integration/GraphQL scope and fingerprints integration exclusions, so silently adding unit as a v1 kind would misstate source identity; leave registry unchanged, while reusing live progress/stage helpers as applicable. A later separately reviewed registry extension can add unit history.

### 4. Evidence and performance boundary

No base run of a unit command exists; existing CI runner-image success on base is not a unit benchmark. Reuse `tests/run.sh` Bats suites and `tests/image-smoke.sh` for final regressions, add focused unit CLI/runner tests, and run one actual consumer unit class with pinned app SHA, image ID, positive test count and cold/warm cache observations when Docker and credentials are available. Cold Composer build previously cost ~3m12s in a different 2026-10-14 integration spike, not a comparable unit measurement. Record wall clock of preparation/snapshot/PHPUnit, cache state and whether requirements held; do not claim a speedup without comparable data. No CI tests, assertions, selection or quality gate are removed. #25 may share helpers later; reconcile on merge instead of implementing generic exec here.

## Risks / Trade-offs

- [Anonymous `/app` plus nested read-only vendor volume can fail on a fresh checkout] → prove a minimal run and fall back to an explicitly disposable uniquely named app volume with targeted cleanup, not a writable host bind.
- [Some unit XML extensions or test code generate files] → writable isolated snapshot; distinguish test failures from environment limitations without altering consumer tests. The actual consumer config registers Allure; verify behavior in a real run.
- [PHPUnit option values interpreted as paths or alternate report config invalidates guard] → focused value/quoting and reserved-option tests; keep original argv and validate/report conflicts before starting the container.
- [Concurrent worktree edits during snapshot are not atomic] → report exact selection and document that a stable checkout is required for reproducible evidence; never claim a clean/verified fingerprint absent a registry extension.
- [Abrupt host SIGKILL prevents trap cleanup] → per-run ownership label/name and documented targeted orphan recovery; normal failures/signals clean up automatically.

## Migration Plan

Additive command, no data migration. Rollback is to stop using `m2t unit` and remove only its verified orphaned disposable containers; shared vendor caches remain managed by existing GC. Do not change live specs or archive until Apply verification succeeds.
