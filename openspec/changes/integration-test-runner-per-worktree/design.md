# Design

## Context

See proposal.md (Why) for the motivation. Facts from the reference Magento 2 repository that shape this design:

- The Magento root is `src/` inside the repository, not the repository root. `dev/`, `setup/`, `lib/` and `pub/` are versioned. `src/vendor`, `src/generated/*`, `src/app/code/Magento/TestModule*` and `dev/tests/integration/etc/install-config-mysql.php` are git-ignored. Only `dev/tests/integration/tmp` exists in git (through its `.gitignore`).
- Agent worktrees live outside the primary checkout (for example `/tmp/opencode/<name>`) and contain no usable `vendor/`. The one observed `src/vendor` is an empty, root-owned directory, which is the trace of an earlier Docker mountpoint.
- `bin/test/integration` writes `install-config-mysql.php` into the checkout, creates the integration database as root, expands glob arguments relative to `src/`, and runs `vendor/bin/phpunit -c phpunit-rancho.xml.dist` from `dev/tests/integration`. That configuration keeps `TESTS_CLEANUP=enabled`, so each run reinstalls the sandbox, at a fixed cost of about 2 minutes.
- The integration framework resolves `TESTS_INSTALL_CONFIG_FILE` by prefixing the integration base directory (`Settings::_resolvePath` concatenates `baseDir . '/' . $path`). An absolute path therefore does not work, but a relative path that climbs out of the directory does. The framework also deploys `Magento_TestModule*` into `src/app/code/Magento` and needs a writable `src/generated`.
- CI (`heavy-tests.yml`) runs each integration shard against its own MariaDB 11.4, OpenSearch 3 (512 MB heap, security disabled) and RabbitMQ 3.13 on PHP 8.4, and generates the install configuration in the job.
- The only Composer repository is `repo.magento.com`, which needs credentials. There are no `path` repositories, and `config.platform` is not pinned. Plugins `magento/*`, grumphp, phpstan/extension-installer and others are allowed.

## Goals / Non-Goals

**Goals:**
- One Compose project per worktree that does exactly what a CI integration shard does, driven by a host CLI that needs only Docker.
- A worktree that is byte-for-byte unchanged by any `m2t` command.
- A second run in the same worktree that pays only for the sandbox reinstall, with no service boot and no vendor build.

**Non-Goals:**
- macOS/Windows hosts: the CLI targets Linux (`flock`, `realpath`), as the current agents do. Portability can come later without changing the specs.
- A shared search engine across instances (see Decision 7).
- Speeding up the sandbox installation itself (snapshots, `TESTS_CLEANUP=disabled`).

## Decisions

### 1. Host CLI is a Bash script with bats tests
`m2t` is a single Bash entry point plus small sourced libraries, tested with bats. It needs only `bash`, `docker`, `docker compose`, `flock`, `realpath` and `sha256sum`, which are all present wherever agents already run the consumer's `bin/` scripts.
*Alternatives:* a Go binary (portable, but adds a toolchain and release step to a tool that mostly shells out to `docker compose`), or Python (still a host runtime).

### 2. Instance = Compose project from a shipped template
The name is `m2t-<slug>-<hash8>`: slug = the worktree basename lowercased to `[a-z0-9-]` and truncated to 20 characters, hash8 = the first 8 hex digits of the SHA-256 of the canonical absolute path. The CLI runs `docker compose -p <name> -f <install-dir>/compose/instance.yaml`, with the worktree path, vendor volume and service images passed as environment variables. Each Compose resource carries the labels `m2t.instance`, `m2t.worktree` and `m2t.vendor-key`, so `status` and `gc` find everything through `docker ... --filter label=`, with no registry to drift.
*Implementation finding:* only the runner container carries `m2t.vendor-key`. Every other container, the network and the volumes carry only `m2t.instance` and `m2t.worktree`. The vendor key changes whenever the lock or the runner image changes. Compose recreates any container whose labels changed, which would restart MariaDB (losing its tmpfs) and OpenSearch for no reason. For a volume or network whose labels changed, Compose stops at an interactive "Recreate (data will be lost)?" prompt, which hung a run indefinitely, beyond `--wait-timeout`. Every Compose call also runs with stdin closed, so no prompt can block a run again.
*Alternatives:* `docker run` per container (re-implements networks and health checks); one Compose file written per worktree (generated files to keep in sync).

### 3. Host state lives outside the worktree
Locks and last-run timestamps live under `${XDG_STATE_HOME:-~/.local/state}/m2t/`: `locks/<instance>.lock`, `locks/vendor-<key>.lock` (shared while a run uses the entry), `locks/vendor-<key>.build.lock` (exclusive while building) and `instances/<instance>.last-run`. A lock is an `flock` on an open file descriptor, which the kernel releases when the holder dies, so a crashed run needs no cleanup.

### 4. Filesystem layout: read-only worktree, volumes for every write
```
/app                                   <- worktree bind, read-only
/app/src/vendor                        <- m2t-vendor-<key>, read-only
/app/src/generated                     <- <instance>_generated
/app/src/app/code/Magento              <- <instance>_testmodules
/app/src/dev/tests/integration/tmp     <- <instance>_sandbox
/app/src/var                           <- <instance>_var
/m2t/etc, /m2t/out                     <- runner-owned, tmpfs
```
The runner runs as a fixed non-root user. Because it never writes to the bind, the host UID does not matter, and worktree files only need to be readable.
**Risk/spike S1:** a mount nested in a read-only bind needs its mountpoint to exist, and `src/generated`, `src/app/code/Magento` and `src/vendor` may be missing from a fresh worktree. Docker cannot create them through a read-only bind, and through a writable bind it would create root-owned empty directories in the worktree, which is exactly the leftover observed. S1 tests a fresh worktree. If the mountpoints cannot be satisfied, the fallback is to mount the worktree read-only at `/src` and assemble `/app` as an overlay (`fuse-overlayfs`, lower = `/src`, upper = an instance volume) inside the runner. Only the runner layer changes: the specs and the CLI stay the same.

**S1 result (2026-10-14, Docker 29.7.2, runc, overlayfs storage, fresh detached consumer worktree at 8c66b851d):**
- The layout above **fails**. `runc create` stops with `make mountpoint "/app/src/vendor": ... mkdirat(... "vendor") Read-only file system (os error 30)`. `git status --porcelain --ignored` and `find -printf '%u %m %T@ %p'` were identical before and after.
- The `fuse-overlayfs` fallback mounts and writes (worktree unchanged), but it needs `--device /dev/fuse` and `CAP_SYS_ADMIN`. A long-lived mount also serves **stale lower-layer content**: after a host edit the container still read the old contents, and a newly created file was invisible. Only an unmount and remount on every run fixes that.
- A copy-based snapshot works with no extra privileges. `rsync -a --delete` of the worktree, excluding the volume paths, into a volume took about 2 s cold and under 1 s warm (120 MB, 10.4k files outside the excluded paths).

**Chosen layout (replaces the one above): read-only worktree at `/src`, per-run rsync snapshot at `/app`.**
```
/src                                   <- worktree bind, read-only (never the cwd of any process)
/app                                   <- <instance>_app, snapshot of /src refreshed before every run
/app/src/vendor                        <- m2t-vendor-<key>, read-only
/app/src/generated                     <- <instance>_generated
/app/src/app/code/Magento              <- <instance>_testmodules
/app/src/dev/tests/integration/tmp     <- <instance>_sandbox
/app/src/var                           <- <instance>_var
/m2t/etc, /m2t/out                     <- runner-owned, tmpfs
```
Before each run the runner executes, as root inside the container, `rsync -a --delete --chown=m2t:m2t` from `/src/` to `/app/`. It excludes `/.git` and the five nested paths, so rsync neither copies nor deletes them. Because `/app` is a volume, Docker can create the nested mountpoints there. The snapshot is refreshed every run, so host edits, new files and deletions are always seen, and any write a test makes to a snapshot file is reverted by the next sync. The runner's processes still never write to `/src`. The runner image carries `rsync` instead of `fuse-overlayfs`, and needs no device or capability beyond Docker's defaults.

### 5. Install configuration via a prepended constant
Before each run, the runner writes `/m2t/etc/install-config-mysql.php`. That file loads the worktree's `install-config-mysql.php.dist` array and replaces only the `db-*`, `opensearch-*`/`search-engine` and `amqp-*` keys with the instance's services. PHPUnit then runs with `-d auto_prepend_file=/m2t/etc/prepend.php`, which defines `TESTS_INSTALL_CONFIG_FILE` as `../../../../../m2t/etc/install-config-mysql.php` (relative to `/app/src/dev/tests/integration`). PHPUnit defines a `<const>` only when it is not already defined, so the project's value is overridden without touching the XML. The sandbox hash comes from the configuration contents, so every instance also gets a distinct sandbox name.
**Spike S2:** confirm the PHPUnit version in the consumer lock skips already-defined constants, and that the framework accepts the climbing relative path. *Fallback:* generate a derived PHPUnit XML in `/m2t/etc`, with every relative path rewritten to an absolute path under `/app/src/dev/tests/integration`.
**S2 result (2026-10-14, PHPUnit 10.5.63, fixture 8c66b851d):** passed, no fallback needed. PHPUnit's `PhpHandler::handleConstants` defines a `<const>` only `if (!defined(...))`. Running `php -d auto_prepend_file=/m2t/etc/prepend.php ../../../vendor/bin/phpunit -c phpunit-rancho.xml.dist <dir>` from `/app/src/dev/tests/integration` logged, in this order: the prepend defining `../../../../../m2t/etc/install-config-mysql.php`, then the generated file reporting `realpath(__FILE__) = /m2t/etc/install-config-mysql.php`. The installer then failed resolving the overridden `db-host` (`s2-nonexistent-db`), which proves the project's `etc/install-config-mysql.php` was not used. The sandbox was created as `tmp/sandbox-0-<sha256 of the generated file>`. Note: `auto_prepend_file` does not apply to `php -r`, which is irrelevant here because PHPUnit runs as a script.
*Alternative rejected:* bind-mounting a generated file over `etc/install-config-mysql.php` (needs a mountpoint file in the worktree, the same problem as S1).

### 6. Database: MariaDB 11.4 on tmpfs, provisioned per run
Data directory on a tmpfs (default size 2 GB, configurable). Server flags: those of the consumer development stack (`max_allowed_packet=64M`, `optimizer_use_condition_selectivity=1`, `optimizer_switch=rowid_filter=off`, `log_bin_trust_function_creators=1`) plus `skip-log-bin` and `innodb_flush_log_at_trx_commit=0`. Before each run, the runner creates the database and user if they are missing, as `bin/test/integration` does. If the database has no tables while a `sandbox-*` exists, for example after the database container restarted, it wipes the sandbox volume first. This prevents the "installed sandbox, empty database" state.

### 7. OpenSearch and RabbitMQ per instance
Each instance runs `opensearchproject/opensearch:3` (single node, security plugin disabled, disk threshold disabled, 512 MB heap) and `rabbitmq:3.13-alpine`, matching CI. A shared OpenSearch with an index prefix per instance would save about 0.7 GB per instance. It was rejected for v1: it reintroduces shared state, it depends on an index-prefix path in the test install that nobody has verified, and the per-instance cost is acceptable for the expected handful of concurrent agents. Images are overridable through `M2T_DB_IMAGE`, `M2T_SEARCH_IMAGE` and `M2T_AMQP_IMAGE`.

### 8. Vendor cache: built from a throwaway copy of `src/`, stored in a keyed volume
Key = the first 16 hex digits of `sha256(sha256(composer.json) + sha256(composer.lock) + runner image ID)`. The volume is `m2t-vendor-<key>`, and its last written file is the marker `.m2t-complete`. A build:
1. takes `locks/vendor-<key>.build.lock`, then rechecks the marker, because another builder may have finished meanwhile;
2. empties the volume if it exists without the marker;
3. runs a one-shot runner container with the worktree read-only at `/src`, copies `/src/src` without `vendor`, `generated`, `var` and `dev/tests/integration/tmp` into a container-local `/build`, and runs `composer install --no-interaction --no-progress` there with dev dependencies, plugins enabled and no optimized classmap;
4. copies `/build/vendor` into the volume, then writes the marker.

A run that uses an entry holds `locks/vendor-<key>.lock` shared for its whole length, and `gc` prunes an entry only while it holds both locks exclusively. *Implementation finding (end-to-end run):* the first version used one lock for both purposes, upgrading shared to exclusive to build. When two worktrees needed the same new key, the builder downgraded to shared and kept it for its whole test run, so the other worktree waited in its exclusive upgrade until that run ended, which serialized the runs. With a separate build lock, the waiting run proceeds as soon as the build ends (`tests/live/vendor-build.sh` checks this). A Docker failure while checking the marker is an error, never "incomplete", so that a builder cannot empty an entry that is in use.
Building from a full copy lets Composer plugins and root autoload see the real tree, and anything they write outside `vendor/` is thrown away. Skipping the optimized classmap keeps autoload path-relative (`__DIR__`), so one entry works under every worktree.
**Spike S3:** confirm that a vendor built at `/build` autoloads project and Magento classes correctly when mounted under a different worktree's `/app/src`.
**S3 result (2026-10-14, fixture 8c66b851d, Magento 2.4.8-p4, PHPUnit 10.5.63):** passed. The build ran from worktree A as above, with plugins enabled: 3 min 12 s cold, 655 MB. GrumPHP installed git hooks into `/build/.git/hooks`, which confirms that plugins write outside `vendor/` and that the throwaway copy is needed. The volume was then mounted read-only at `/app/src/vendor` under worktree B's snapshot. With `app/autoload.php` plus `dev/tests/integration/framework/autoload.php`, `Vendor\Module\Model\DataProvider`, `Magento\TestFramework\Bootstrap`, `Magento\Framework\App\Bootstrap` and `PHPUnit\Framework\TestCase` all resolved to paths under `/app/src`. A write to `/app/src/vendor` failed with `Read-only file system`, even as root.
Credentials: `COMPOSER_AUTH` is passed to the build container only, as an environment variable with no value on the command line (`-e COMPOSER_AUTH`). `M2T_COMPOSER_AUTH_FILE` works the same way: the host CLI reads the file and passes its contents in `COMPOSER_AUTH`, again by name only. *(S3 finding: the bind-mount at `/run/secrets/auth.json` failed with `Permission denied`, because a typical `auth.json` is mode 0600 and owned by the host user, and the runner's fixed UID cannot read it.)* Composer's download cache is the shared volume `m2t-composer-cache`, which holds packages but never credentials.

### 9. Run flow
```
m2t test <args>
  resolve worktree -> instance name, vendor key
  ensure vendor (Decision 8)                   -- may build
  take instance lock (wait | --no-wait)
  compose up -d --wait (timeout M2T_STARTUP_TIMEOUT, default 180s)
  exec runner: check-platform-reqs -> provision DB -> sandbox guard
               -> write install config -> expand args -> phpunit
  [--junit] compose cp runner:/m2t/out/junit.xml <host path>
  record last-run, release lock, exit with phpunit code or CLI code
```
`composer check-platform-reqs --lock` runs offline against the lock, which gives the platform-mismatch error before any installation. The vendor builder runs the same check before `composer install`, so a lock the runner cannot satisfy yields 76, not 70. *Implementation finding:* `check-platform-reqs --lock` checks the locked packages and the root `composer.json`, but not the root `platform` recorded in the lock, which `composer install` also enforces. The check therefore also compares that recorded `platform` with the runtime, using the semver library inside Composer's phar.
*Implementation findings for the run itself:*
- The snapshot sync (`m2t-sync`, as root) runs before every run.
- `m2t-run` re-executes itself under `setsid`, so that one session holds every process of the run (PHPUnit and the `setup:install` it spawns). On SIGINT or SIGTERM the CLI stops that session inside the runner (`m2t-stop`) before exiting with 130. A run whose CLI was killed outright is stopped by the next `m2t-run`.
- Compose execs run without a TTY, so that Ctrl-C reaches the CLI.
- The JUnit report is streamed out with `compose exec ... cat`, because `docker cp`/`compose cp` cannot read the `/m2t/out` tmpfs.
- Before PHPUnit starts, the runner logs whether a sandbox from a previous run exists or a fresh installation follows.

*Implementation finding (end-to-end run, 2026-10-14):* the whole consumer suite (444 tests) in one PHPUnit process exhausted the 2 GB `memory_limit` that tasks.md 2.1 specified, at about 280/444. CI runs with `setup-php`'s unlimited default and splits the suite across two shards. With your agreement, the runner defaults to `memory_limit=4G`, and `M2T_PHP_MEMORY_LIMIT` overrides it per run (`-1` for unlimited). A bound stays because several agents share one host.

### 10. CLI exit codes
PHPUnit uses 0 (success), 1 (failure) and 2 (exception), and those pass through unchanged. CLI codes, documented in `m2t --help`: 64 invalid arguments, 65 not a Magento worktree, 69 service startup failed, 70 vendor build failed, 73 instance busy (`--no-wait`), 76 platform mismatch, 78 configuration error (Docker missing, bad environment value).

## Risks / Trade-offs

- [Nested read-only mounts unworkable on a fresh worktree (S1)] → overlay fallback in the runner, decided before the CLI is built on top of it. That is why S1 is the first task.
- [PHPUnit redefines constants, or the framework rejects the climbing path (S2)] → derived-XML fallback, with no spec change.
- [Off-tree vendor build breaks root autoload or plugins (S3)] → fall back to building inside a per-instance copy of `src/`. This loses cross-worktree sharing, but behavior stays the same.
- [About 2 GB of RAM per instance; many idle agents exhaust memory] → `m2t gc --idle`, `m2t status` showing every instance, and a tmpfs and heap sized through environment variables.
- [tmpfs data lost on container restart] → the sandbox guard (Decision 6), plus a full reinstall that already happens on every run.
- [Worktree files that are not world-readable (for example 0600)] → the runner fails with a clear "cannot read" error. Documented as a requirement on worktrees.
- [A new runner image changes every vendor key, so the first runs rebuild] → expected and correct. `gc` prunes the old entries.
- [`composer install` from `repo.magento.com` is slow or rate-limited] → the shared download cache makes rebuilds for small lock changes mostly local.

## Migration Plan

Additive. The consumer's existing `bin/test/integration` flow keeps working. Agents adopt `m2t` once a follow-up change in the consumer repository updates `AGENTS.md`. Rollback is to stop using `m2t` and run `m2t gc --idle 0s` plus removing `m2t-*` volumes. Nothing in the consumer repository depends on this tool.

## Open Questions

- Whether a shared OpenSearch with index prefixes is worth adding later, decided on measured memory pressure once several agents use `m2t`.
- Distribution of `m2t` to agents (a `PATH` entry pointing at this repository versus a packaged install). It does not affect behavior.
