# m2t: Magento 2 integration tests, one isolated instance per worktree

`m2t` runs a Magento 2 project's integration test suite (`src/dev/tests/integration`) in
Docker. Every git worktree gets its own long-lived instance: a runner (PHP 8.4), MariaDB 11.4,
OpenSearch 3 and RabbitMQ, on a private network. Agents working in different worktrees can run
integration tests at the same time without sharing a database, a sandbox or generated code.

- The worktree is **never written to**: no `vendor/`, no `generated/`, no
  `install-config-mysql.php`, no ownership changes. The runner reads it through a read-only
  mount and tests a fresh snapshot of it on every run.
- The host needs **only Docker**. No PHP, Composer or Magento tooling is needed.
- Instances **publish no host ports**, so they never collide with each other or with the
  project's development stack.
- `vendor/` is built once per `composer.lock` and shared read-only by every worktree with the
  same dependencies.

It was built for the Rancho das Figueiras Magento 2 repository, whose Magento root is `src/`
inside the repository. Any Magento 2.4.8+ project with that layout works.

## Host requirements

- Linux with Docker Engine and Docker Compose v2 (`docker compose`), usable by your user.
- `bash`, `flock`, `realpath`, `sha256sum`, GNU `date`/`stat`/`numfmt` (coreutils, util-linux).
- Worktree files must be readable by other users (the runner reads them as a fixed non-root
  user). Git's defaults (0644/0755) are fine.
- Credentials for `repo.magento.com` (see [Credentials](#credentials)).
- Memory: about 1.5 GB per idle instance (see [Resource sizing](#resource-sizing)).

## Install

```sh
git clone https://github.com/rocker-code/m2t.git ~/tools/m2t
export PATH="$HOME/tools/m2t/bin:$PATH"     # add to ~/.bashrc or the agent's environment
export M2T_COMPOSER_AUTH_FILE=~/.composer/auth.json
m2t --help
```

`bin/m2t` may also be symlinked into a directory on `PATH`. The runner image builds
automatically the first time it is needed, and again whenever this repository's runner sources
change.

## Usage

Run from anywhere inside a worktree (the nearest ancestor holding `src/composer.json` and
`src/dev/tests/integration` is the worktree):

```sh
m2t test app/code/Rancho/Club/Test/Integration --filter FavoriteFlowTest
m2t test 'app/code/Rancho/*/Test/Integration'            # globs expand in sorted order
m2t test --junit /tmp/report.xml app/code/Rancho/Club/Test/Integration
m2t status
m2t down
```

| Command | What it does |
| --- | --- |
| `m2t test [--no-wait] [--config <file>] [--junit <path>] <path>... [phpunit options]` | Runs PHPUnit from `src/dev/tests/integration`. Paths are relative to `src/` and may be globs. Arguments starting with `-` (and the values of PHPUnit options such as `--filter`) are passed to PHPUnit unchanged. The configuration is `--config`, else `phpunit-rancho.xml.dist`, else `phpunit.xml.dist`. Output streams live, and the exit code is PHPUnit's. |
| `m2t down` | Removes this worktree's instance: containers, network and every per-instance volume. The shared vendor cache is kept. |
| `m2t reset` | Discards the integration database, sandbox, generated code and deployed test modules, so the next run installs from scratch. Use it after an interrupted or broken run. |
| `m2t status` | Lists every instance: state (`running`, `stopped`, `busy`), last run, vendor key, worktree, and `orphaned` when the worktree is gone. |
| `m2t gc [--idle <duration>]` | Removes instances whose worktree no longer exists. With `--idle 12h` (`s`, `m`, `h`, `d`), it also removes instances with no run in that period. Then it removes vendor caches that no instance uses. Busy instances and caches are never touched. Reports the space freed. |

Global option: `--worktree <path>` targets the worktree containing `<path>` instead of the
current directory. `down` and `reset` accept `--no-wait` too.

### What a run does

1. Builds the runner image if needed, and the vendor cache for this `composer.json` +
   `composer.lock` + runner image if needed (one build at a time per key; others wait).
2. Takes the instance's run lock. A second run in the same worktree waits and says so, or
   exits 73 with `--no-wait`.
3. Creates the instance, or reuses it if it is already running, and waits until every service
   is healthy (`M2T_STARTUP_TIMEOUT`).
4. Refreshes the instance's snapshot of the worktree (rsync, about 1 s), so edits, new files
   and deletions are always picked up.
5. Checks the PHP platform against the lock, creates the integration database and user, writes
   the instance's install configuration from `install-config-mysql.php.dist` (only the database,
   search and AMQP connection options are overridden; a stale `install-config-mysql.php` in the
   worktree is ignored), and runs PHPUnit. `TESTS_CLEANUP` stays whatever the configuration
   says, so with Rancho's configuration every run reinstalls the sandbox.

Ctrl-C stops the run inside the instance too. The next run starts cleanly.

### Exit codes

| Code | Meaning |
| --- | --- |
| 0 | tests passed (PHPUnit) |
| 1 | tests failed (PHPUnit) |
| 2 | PHPUnit error or exception |
| 64 | invalid arguments (including a test path that matches nothing) |
| 65 | not a Magento worktree |
| 69 | service startup failed (the message names the failed services) |
| 70 | vendor build failed (including missing credentials) |
| 73 | instance busy (`--no-wait`) |
| 76 | platform mismatch: the lock needs a PHP version or extension the runner lacks |
| 78 | configuration error (Docker or Compose missing, daemon unreachable, bad variable) |
| 130 | interrupted |

## Configuration

All configuration is through environment variables. All of them are optional, except that a
vendor build needs credentials.

| Variable | Default | Purpose |
| --- | --- | --- |
| `COMPOSER_AUTH` | none | Composer credentials as JSON (the contents of an `auth.json`). |
| `M2T_COMPOSER_AUTH_FILE` | none | Path of an `auth.json`, read on the host when `COMPOSER_AUTH` is unset. |
| `M2T_STARTUP_TIMEOUT` | `180` | Seconds to wait for the services to become healthy. |
| `M2T_PHP_MEMORY_LIMIT` | `4G` | PHPUnit's `memory_limit` for a run (`-1` for unlimited, as in CI). |
| `M2T_DB_IMAGE` | `mariadb:11.4` | Database image. |
| `M2T_SEARCH_IMAGE` | `opensearchproject/opensearch:3` | Search engine image. |
| `M2T_AMQP_IMAGE` | `rabbitmq:3.13-alpine` | Message broker image. |
| `M2T_DB_TMPFS_SIZE` | `2g` | Size of the tmpfs holding MariaDB's data. |
| `M2T_SEARCH_HEAP` | `512m` | OpenSearch JVM heap (`-Xms`/`-Xmx`). |
| `M2T_RUNNER_IMAGE` | built from `runner/` | Use a prebuilt runner image instead of building one. |
| `XDG_STATE_HOME` | `~/.local/state` | Host state (locks, last-run times) lives in `$XDG_STATE_HOME/m2t`. |

Image or size changes apply when an instance is next created (after `m2t down`).

## Credentials

The vendor cache is built with `composer install` from `repo.magento.com`, which needs
credentials. Provide them in one of two ways:

```sh
export M2T_COMPOSER_AUTH_FILE=~/.composer/auth.json     # path of an auth.json
export COMPOSER_AUTH="$(cat ~/.composer/auth.json)"     # or the JSON itself
```

The CLI hands them to the one-shot build container only, as the `COMPOSER_AUTH` environment
variable passed by name (never on a command line). They are not stored in any image, vendor
cache, instance or log, and test runs never see them. Without credentials, a run that needs a
build exits 70 and says how to provide them. Runs whose vendor cache already exists need no
credentials.

## Resource sizing

Measured on the Rancho repository (Magento 2.4.8-p4) on a 4-core, 16 GB Linux host. See
[Measurements](#measurements).

- **Memory per instance:** about 1.5 GB idle (OpenSearch about 1.0 GB, MariaDB 0.3–0.4 GB,
  RabbitMQ 0.1–0.15 GB, runner about 30 MB). A run adds PHP itself: 0.2–0.5 GB for a focused
  run, and 2 GB or more for the whole Rancho suite in one process (the limit is 4 GB, set by
  `M2T_PHP_MEMORY_LIMIT`). The MariaDB tmpfs grows with the installed sandbox.
  Several concurrent instances need several GB. Use `m2t gc --idle <duration>` to reclaim idle
  ones, and lower `M2T_SEARCH_HEAP` or `M2T_DB_TMPFS_SIZE` if needed.
- **Disk:** each vendor cache is about 0.5–0.7 GB, shared by every worktree with the same lock.
  Each instance holds about 0.1–0.3 GB of volumes. Composer's download cache
  (`m2t-composer-cache`) is shared.
- **Time:** the first run in a worktree pays for the vendor build (about 3 minutes with a warm
  download cache, if no other worktree already built that lock) and the service boot (under a
  minute once images are pulled). Later runs pay only for the sandbox reinstall that
  `TESTS_CLEANUP=enabled` requires.

### Measurements

Observed during development (2026-10-14, Rancho 8c66b851d, Docker 29.7.2, 4 cores, 16 GB).
The systematic measurement (tasks.md 9.3) is still pending.

| What | Observed |
| --- | --- |
| Idle instance | about 1.4–1.6 GB (OpenSearch 1.0 GB, MariaDB 0.3–0.4 GB, RabbitMQ 0.12–0.14 GB, runner 10–30 MB) |
| Runner during a whole-suite run | up to about 2.1 GB (PHP) |
| Cold start with cached images | about 55 s until every service is healthy |
| Vendor build (warm download cache) | about 3 min, 655 MB on disk (466 MB apparent) |
| First focused run in a new worktree | about 5–7 min (image build, vendor build, boot, sandbox install, tests) |
| Second focused run (`MenuSampleData`, 2 tests) | about 1 min 45 s, same containers, no vendor build or boot |
| Snapshot refresh | about 2 s cold, under 1 s warm (120 MB, 10.4k files) |

## Troubleshooting

- **`not inside a Magento worktree` (65):** run from inside the worktree or pass
  `--worktree <path>`. The worktree must contain `src/composer.json` and
  `src/dev/tests/integration`.
- **`building the vendor cache needs Composer repository credentials` (70):** set
  `M2T_COMPOSER_AUTH_FILE` or `COMPOSER_AUTH`.
- **`vendor cache build failed` (70):** Composer's output is printed above the message. Fix
  the cause (credentials, network, lock) and run again. An interrupted or failed build is never
  used: the next run rebuilds it.
- **`did not become healthy` (69):** see `docker compose -p <instance> logs <service>`. Common
  causes are too little memory for OpenSearch (lower `M2T_SEARCH_HEAP`) or a slow first image
  pull (raise `M2T_STARTUP_TIMEOUT`).
- **`Allowed memory size of ... exhausted`:** raise `M2T_PHP_MEMORY_LIMIT` (e.g. `6G` or `-1`),
  or run fewer modules per invocation.
- **`platform mismatch` (76):** the lock needs a newer PHP or an extension the runner lacks.
  Update `runner/Dockerfile`.
- **`waiting for instance ...`:** another run in the same worktree is in progress. Use
  `--no-wait` to fail fast, or `m2t status` to see what is busy.
- **A broken or half-installed sandbox:** `m2t reset`, then run again. If the database
  container restarted (losing its tmpfs), the next run notices the empty database and wipes
  the stale sandbox by itself.
- **`cannot read the worktree`:** worktree files must be readable by other users.
- **Inspecting an instance:** `docker compose -p <instance> ps`, or
  `docker exec -it <instance>-runner-1 bash` (the snapshot is in `/app`, and the generated
  install configuration is in `/m2t/etc`).
- **Removing everything:** `m2t gc --idle 0s`, then
  `docker volume rm $(docker volume ls -q --filter label=m2t.kind)` and
  `docker image rm $(docker image ls -q --filter label=m2t.kind=runner)`.

## How it works

```
/src                                 worktree, read-only bind (only ever read)
/app                                 <instance>_app: snapshot of /src, refreshed every run
/app/src/vendor                      m2t-vendor-<key>, read-only, shared
/app/src/generated                   <instance>_generated
/app/src/app/code/Magento            <instance>_testmodules
/app/src/dev/tests/integration/tmp   <instance>_sandbox
/app/src/var                         <instance>_var
/m2t/etc, /m2t/out                   tmpfs: install configuration, JUnit report
```

- An instance is the Compose project `m2t-<slug>-<hash8>` (`skills/m2t-integration-tests/scripts/compose/instance.yaml`). The slug
  comes from the worktree's directory name and the hash from its canonical path. Resources are
  found through their `m2t.instance` and `m2t.worktree` labels. The runner also carries
  `m2t.vendor-key`.
- The runner image (`runner/Dockerfile`) is PHP 8.4 CLI with the extensions Rancho's CI uses,
  Composer 2, the MariaDB client and rsync. It runs as user `m2t` (UID 10001).
- The vendor key is the first 16 hex digits of
  `sha256(sha256(composer.json) + sha256(composer.lock) + runner image ID)`. The builder copies
  `src/` into a throwaway directory, runs `composer install` there (dev dependencies, plugins
  on, path-relative autoload), and copies only `vendor/` into the volume. A `.m2t-complete`
  marker is written last.
- The install configuration is generated in `/m2t/etc`. PHPUnit runs with
  `-d auto_prepend_file=/m2t/etc/prepend.php`, which defines `TESTS_INSTALL_CONFIG_FILE` before
  PHPUnit reads its XML (PHPUnit only defines a `<const>` that is not defined yet).
- Locks are `flock`s under `$XDG_STATE_HOME/m2t/locks`, released by the kernel if the holder
  dies.

The design and its spikes are recorded in
`openspec/changes/integration-test-runner-per-worktree/design.md`.

## Prebuilt runner image

The `runner-image` GitHub Actions workflow lints and tests every push and pull request. From
`main` and from version tags (`v*`), it publishes the runner image to GitHub Packages:

| Tag | Source |
| --- | --- |
| `ghcr.io/rocker-code/m2t-runner:main` | latest `main` |
| `ghcr.io/rocker-code/m2t-runner:<version>`, `:<major>.<minor>` | tag `v<version>` |
| `ghcr.io/rocker-code/m2t-runner:sha-<short sha>` | every published commit |

To use it instead of building locally:

```sh
echo "$GITHUB_TOKEN" | docker login ghcr.io -u <github user> --password-stdin   # private package
export M2T_RUNNER_IMAGE=ghcr.io/rocker-code/m2t-runner:main
```

`m2t` pulls the image if it is not present. Pin a version or `sha-` tag for reproducible vendor
caches: the vendor key includes the image ID, so every new image means one new vendor build.
Pull a moving tag such as `:main` again yourself (`docker pull`) when you want its updates.

## Agent skill

`skills/m2t-integration-tests/SKILL.md` teaches coding agents (Claude Code, Codex, OpenCode
and others supported by [skills.sh](https://skills.sh/)) how to use m2t: when to use it, how to
run focused tests, what each exit code means, and the housekeeping and safety rules. Install it
with the skills CLI:

```sh
npx skills add rocker-code/m2t --skill m2t-integration-tests
```

The skill carries the whole host CLI (`scripts/m2t`, `scripts/lib/`, `scripts/compose/`), so
installing it also installs m2t. An installed skill has no `runner/` sources, so it uses the
published runner image (`ghcr.io/rocker-code/m2t-runner:main`, see
[Prebuilt runner image](#prebuilt-runner-image)) unless `M2T_RUNNER_IMAGE` says otherwise. To
call it as `m2t`, link it onto `PATH`, for example:

```sh
ln -s "$(pwd)/.claude/skills/m2t-integration-tests/scripts/m2t" ~/.local/bin/m2t   # path depends on the agent
```

In this repository, `bin/m2t` is a link to the same script, and the runner image is built from
`runner/`.

## Development

```sh
tests/run.sh                 # bats suites (runner + CLI) inside a test image; needs only Docker
tests/image-smoke.sh         # runner image: PHP 8.4, extensions, tools, non-root user
tests/live/vendor-build.sh <worktree A> <worktree B>     # concurrent and killed vendor builds
tests/live/no-credentials.sh ~/.composer/auth.json [log...]  # no credential leaks
```

`tests/run.sh` takes bats arguments, for example `tests/run.sh tests/cli/lock.bats`.
