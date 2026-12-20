# Tasks

## 1. Spikes that gate the layout (design.md Decisions 4, 5, 8)

- [x] 1.1 Spike S1: on a fresh consumer worktree with no `src/vendor`, `src/generated` or `src/app/code/Magento`, start a throwaway container with the worktree bind-mounted read-only at `/app` and named volumes at the four nested paths of Decision 4. Record whether it starts and whether `git status --porcelain --ignored` and `find -newer` in the worktree show any change. If it fails, prove the `fuse-overlayfs` fallback the same way. Record the chosen layout and the evidence in design.md Decision 4.
- [x] 1.2 Spike S2: in a container with the consumer lock's PHPUnit, run the integration bootstrap with `-d auto_prepend_file` defining `TESTS_INSTALL_CONFIG_FILE` as the climbing relative path. Verify that the framework loads the generated file (log the resolved path) and that PHPUnit does not redefine the constant. On failure, prove the derived-XML fallback. Record the result in design.md Decision 5.
- [x] 1.3 Spike S3: build `vendor/` from a copy of `src/` at `/build` per Decision 8, mount it read-only under a different worktree's `/app/src/vendor`, and verify that `php -r` autoloads a consumer module class and `Magento\TestFramework\Bootstrap`. Record the result in design.md Decision 8.

## 2. Runner image

- [x] 2.1 Create `runner/Dockerfile` (PHP 8.4 CLI, the extensions listed in the consumer's `heavy-tests.yml`, Composer 2, the MariaDB client, `fuse-overlayfs` only if S1 chose it, and a fixed non-root user, `memory_limit=2G`). Verify with `docker build` and a smoke test that asserts `php -m` contains every required extension.
- [x] 2.2 Add the runner's in-container scripts directory (`/m2t/bin`) with a shared shell library for logging and CLI exit codes (design.md Decision 10). Verify with a bats test run inside the image.

## 3. Instance Compose template

- [x] 3.1 Create `compose/instance.yaml` with `runner`, `db` (MariaDB 11.4 on tmpfs with the Decision 6 flags), `search` (OpenSearch 3, 512 MB heap, security off) and `amqp` (RabbitMQ 3.13). Each has a healthcheck and the `m2t.*` labels, and none publishes a port. The mounts follow the layout settled in 1.1, and images and sizes come from `M2T_*` variables. Verify that `docker compose -p m2t-smoke config` renders with no `ports:` keys and that `up --wait` reaches healthy for every service.

## 4. CLI core

- [x] 4.1 Create the `bin/m2t` entry point and `lib/` with subcommand dispatch, `--help` listing every subcommand and the exit-code table, and a configuration error (78) when Docker or Compose v2 is missing. Verify with bats tests for help output and missing-docker handling (PATH stub).
- [x] 4.2 Implement worktree resolution (`--worktree` or an ancestor walk for `src/composer.json` + `src/dev/tests/integration`), canonical path, instance naming (`m2t-<slug>-<hash8>`) and the host state directory (Decision 3). Verify with bats tests for the "same worktree from subdirectories", "same basename in different paths" and "no worktree → 65" scenarios.
- [x] 4.3 Implement the instance lock with `flock` (wait with a "waiting for instance" message, `--no-wait` → 73). Verify with bats tests for waiting, busy and "holder killed → next run acquires".

## 5. Vendor cache

- [x] 5.1 Implement the vendor key (Decision 8) and lookup of complete entries (volume plus marker). Verify with bats tests that identical json/lock/image give the same key and that a change to any of the three changes it.
- [x] 5.2 Implement the build: lock per key, recheck, empty an incomplete volume, the one-shot build container on a throwaway copy of `src/`, the shared download cache, and the marker written last. Verify with an integration test: two concurrent `m2t` invocations needing a new key run exactly one build, and a killed build leaves no marker, so the next run rebuilds.
- [x] 5.3 Implement credential handling (`COMPOSER_AUTH` passed by name only, or a `M2T_COMPOSER_AUTH_FILE` read-only secret mount) and the missing-credentials error (70). Verify that `docker inspect` of instance containers and `grep -r` over the vendor volume show no credential value, and that a build without credentials exits 70 with guidance.
- [x] 5.4 Mount the entry read-only at `src/vendor` in instances. Verify that a write attempt from the runner fails and that a worktree's own `src/vendor` is ignored and unchanged.

## 6. Instance lifecycle commands

- [x] 6.1 Implement create-or-reuse (`compose up -d --wait` with `M2T_STARTUP_TIMEOUT`, failure → 69 naming the unhealthy service) and last-run recording. Verify that a second run does not recreate the containers (container IDs stay the same) and that a stubbed unhealthy DB yields 69.
- [x] 6.2 Implement `m2t down` (remove the instance, its network and its per-instance volumes; nothing to remove → success message). Verify with two instances that only the current one and its volumes disappear and that the vendor volume survives.
- [x] 6.3 Implement `m2t reset` (clear the database, sandbox, generated and testmodules volumes). Verify that after an interrupted run plus reset, the next run logs a fresh sandbox install.
- [x] 6.4 Implement `m2t status` (worktree, state running/stopped/busy, last run, vendor key, orphan marker) from Docker labels and the state directory. Verify with bats tests against stubbed `docker` output, plus one live check.
- [x] 6.5 Implement `m2t gc` (orphaned worktrees, `--idle <duration>`, skip locked instances, prune vendor entries no instance uses and no lock holds, report what was removed and the space freed). Verify by deleting a worktree directory and running gc, and confirm that a busy instance survives `--idle 0s`.

## 7. Test execution

- [x] 7.1 Implement the pre-run platform check (`composer check-platform-reqs --lock` inside the runner → 76 with required and actual versions). Verify with a fixture lock that requires PHP 8.5.
- [x] 7.2 Implement database provisioning and the sandbox guard (Decision 6). Verify that a fresh instance gets the database and user, and that restarting `db` and running again wipes the stale sandbox instead of failing.
- [x] 7.3 Implement install-config generation from `install-config-mysql.php.dist` with connection-key overrides, and its wiring per the result of 1.2. Verify that a non-connection option is preserved and that a stale worktree `install-config-mysql.php` pointing at `db` is not used.
- [x] 7.4 Implement argument handling (paths relative to `src/`, sorted glob expansion, `-` options passed through, no match → 64), configuration selection (`phpunit-rancho.xml.dist`, then `phpunit.xml.dist`, or `--config`), output streaming and PHPUnit exit code pass-through. Verify with bats tests for the argument scenarios and a live run where one failing test yields exit 1.
- [x] 7.5 Implement `--junit <host path>` (`--log-junit` to `/m2t/out`, then `compose cp`). Verify that the report exists at the requested path and that no file appears on the host without the flag.

## 8. Documentation

- [x] 8.1 Write `README.md`: purpose, host requirements, install (`PATH`), configuration variables, credentials, every subcommand, the exit codes, resource sizing and troubleshooting. Verify by following the README from a clean shell on a fresh consumer worktree to a green focused run.

## 9. End-to-end verification with the test project

> **Deferred by the user's decision (2026-10-15), still open.** Two concurrent whole-suite runs (A clean, B with a deliberate failure) reached 378/444 and 378/445 with no cross-instance errors. B listing 445 tests showed that each instance ran its own worktree's code. The host then ran low on memory and Claude Code stopped the runs, so neither finished. Both runs were stopped cleanly inside the runners. The user accepted the risk of releasing without 9.1–9.3 and will test in practice. The worktree-A "before" snapshot for 9.2 was taken, but the "after" comparison was not. The partial measurements are in README.md, Measurements.

- [ ] 9.1 Run the consumer integration suite concurrently from two worktrees on different branches, where one branch carries a deliberately failing test. Verify that each run reports its own branch's result (one green, one failing) and that neither shows connection or sandbox errors caused by the other.
- [ ] 9.2 Around a full run, `reset` and `down` in a worktree, capture `git status --porcelain --ignored` plus `find . -printf '%u %m %T@ %p\n'` before and after. Verify that they are identical.
- [ ] 9.3 Measure and record in README.md the RAM per idle instance and per running instance and the wall time of a second focused run versus the first. Verify that the second run starts PHPUnit without a vendor build or service boot.

## Workflow follow-up

- Follow-up change in the reference Magento 2 repository: point `AGENTS.md` (Integration Test Sandbox Recovery) at `m2t` and lift the "do not run integration suites concurrently" rule for `m2t` runs.
- Archive this change after review and the end-to-end verification are complete.
