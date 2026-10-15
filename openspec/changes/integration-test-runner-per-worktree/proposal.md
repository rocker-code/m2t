# Proposal

## Why

Agents working on the Rancho das Figueiras Magento 2 project run integration tests often, each in its own git worktree. Today all of them share one docker-magento stack that bind-mounts the primary checkout's `src/`. So a worktree tests the wrong code, and every concurrent run fights over a single `magento_integration_tests` database, a single `dev/tests/integration/tmp/sandbox-*` and a single generated `install-config-mysql.php`. Because `TESTS_CLEANUP=enabled` reinstalls the sandbox on every run, two concurrent agents corrupt each other's installation. The project's `AGENTS.md` now forbids concurrent integration runs, which serializes all agent work. CI already proves the fix: every integration shard gets its own VM with its own services. This change brings that model to localhost, with one isolated instance per worktree.

## What Changes

- New Docker runner image (PHP 8.4 CLI plus the Magento extensions) that runs only the Magento integration test suite (`phpunit-rancho.xml.dist` or a caller-chosen config) against a worktree's `src/`.
- New per-worktree test instance: a long-lived Compose project derived from the worktree path. It has its own network, its own MariaDB 11.4 on tmpfs, OpenSearch 3 and RabbitMQ, and publishes no host ports.
- New host CLI (`m2t`) that agents call from inside a worktree: `m2t test <path> [phpunit options]`, `m2t down`, `m2t reset`, `m2t gc`, `m2t status`. The host needs only Docker and Docker Compose. It needs no PHP, Composer or Magento tooling.
- Writable paths the integration framework touches (`generated/`, `app/code/Magento` test modules, `dev/tests/integration/tmp`) live in per-instance volumes. The worktree is never written to.
- The runner generates the install configuration for each instance and keeps it outside the worktree. Each instance therefore connects only to its own services and gets its own sandbox.
- New shared vendor cache: a one-shot builder runs `composer install` in a throwaway copy, from the worktree's `composer.json`/`composer.lock`, and stores `vendor/` in a read-only volume. The volume key is lock + json + image. Worktrees with the same key share it. Repository credentials reach only the builder.
- Out of scope: GraphQL/api-functional tests, Redis, splitting one suite across several instances, database snapshots, Magento versions below 2.4.8, and the Rancho `AGENTS.md` update that points agents at `m2t` (a follow-up in the Rancho repository).

## Capabilities

### New Capabilities
- `test-instance-lifecycle`: Identity, isolation and lifecycle of the per-worktree test instance: naming, creation, the per-instance run lock, teardown, reset, orphan garbage collection, and the guarantee that instances share no state and the worktree is not written to.
- `integration-test-execution`: How a test run executes inside an instance: the runner environment, the per-instance install configuration, the integration database setup, the PHPUnit invocation and argument handling, and the exit-code and JUnit reporting returned to the caller.
- `vendor-cache`: How a worktree gets `vendor/` without host tooling: the cache key, the builder, concurrent-build safety, credential handling, the read-only mount and pruning.

### Modified Capabilities
<!-- None: this repository has no existing specs. -->

## Impact

- New repository contents: the runner Dockerfile, the Compose template for an instance, the builder definition, the `m2t` CLI and their tests.
- Host requirements: Docker Engine and Docker Compose v2. The vendor builder needs `repo.magento.com` credentials (`COMPOSER_AUTH`).
- Resources: each live instance holds about 1.5–2.5 GB of RAM (MariaDB tmpfs, a 512 MB OpenSearch heap, RabbitMQ, PHP itself, which a whole-suite run can push past 2 GB (4 GB limit by default, configurable)). Each distinct vendor key holds one vendor volume.
- Consumers: the Rancho das Figueiras Magento 2 repository and its agents. That repository's existing `bin/test/integration` flow keeps working unchanged.
