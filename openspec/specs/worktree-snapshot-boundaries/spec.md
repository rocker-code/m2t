# worktree-snapshot-boundaries Specification

## Purpose
Defines which worktree entries the m2t preparation phases (vendor build, integration snapshot and GraphQL snapshot) copy from a read-only checkout, which host runtime files they never read, and how unreadable required inputs fail without leaving reusable partial state.

## Requirements

### Requirement: Host runtime files are never read by preparation
The vendor build, the integration snapshot and the GraphQL snapshot SHALL NOT read or copy these host runtime files: `src/app/etc/env.php`, `src/auth.json`, `src/.env`, `src/nginx.conf`, `src/dev/tests/integration/etc/install-config-mysql.php`, `src/dev/tests/api-functional/config/install-config-mysql.php` and the repository-root `.env`. Their mode, owner and presence SHALL NOT affect any phase.

#### Scenario: Protected runtime files with readable inputs
- **WHEN** the worktree has `src/app/etc/env.php` and `src/nginx.conf` in mode 600, owned by a different user than the runner, and every other entry is readable
- **THEN** the vendor build completes and writes its completion marker, and the integration and GraphQL snapshots complete, so the run reaches PHPUnit

#### Scenario: Excluded files are absent from every output
- **WHEN** any of the listed runtime files exists in the worktree and a phase completes
- **THEN** that file is absent from the vendor cache entry and from the instance snapshot, and phase output and logs do not contain its content

### Requirement: Versioned inputs are preserved
Every worktree entry not in the runtime catalog and not otherwise excluded (`vendor`, `generated`, `var`, integration `tmp`, `.git`, and integration's separately deployed `app/code/Magento`) SHALL be copied unchanged. This includes templates such as `env.php.template`, `*.dist` and `*.sample` files, `app/etc/config.php` and every file a Composer plugin or script of the project reads.

#### Scenario: Composer script reads a versioned file
- **WHEN** the project's `composer install` runs a root script or plugin that reads a versioned file under `src/`
- **THEN** the vendor build finds that file with its versioned content and installation succeeds

#### Scenario: Templates remain available to sandbox generators
- **WHEN** a GraphQL snapshot is synchronized from a worktree with `src/app/etc/env.php.template` and `install-config-mysql.php.dist` files
- **THEN** the snapshot contains those templates, and the sandbox's `env.php` and install configuration are produced only by m2t's isolated generators

### Requirement: Stale excluded copies are removed
Synchronizing an instance snapshot SHALL remove any runtime catalog file already in a reused snapshot volume, in both the integration and GraphQL scopes, before tests use the snapshot.

#### Scenario: Reused volume contains an excluded copy
- **WHEN** an instance snapshot from an earlier m2t version holds `src/app/etc/env.php`, `src/auth.json` or `src/nginx.conf` and the next run synchronizes it
- **THEN** those files are absent after synchronization, while other snapshot content matches the worktree

### Requirement: Unreadable required input fails specifically
When a preparation phase cannot read an entry it must copy, it SHALL fail before using the copy, with a diagnostic naming the phase (`vendor build`, `integration snapshot` or `GraphQL snapshot`) and the worktree-relative path. The vendor build exits with the vendor-build code (70); a snapshot exits with the configuration code (78).

#### Scenario: Vendor build input is unreadable
- **WHEN** a non-catalog file under `src/` cannot be read by the vendor builder
- **THEN** the build exits 70 with a message naming `vendor build` and that path, no completion marker is written, and the next run for that key rebuilds

#### Scenario: Snapshot input is unreadable
- **WHEN** a non-catalog file cannot be read during snapshot synchronization
- **THEN** synchronization exits 78 with a message naming the snapshot scope and that path, and no PHPUnit or GraphQL preparation starts in that run

### Requirement: Vendor cache identity is unchanged
The vendor cache key SHALL remain derived only from `src/composer.json`, `src/composer.lock` and the runner image ID. An entry SHALL be reused only when its completion marker exists.

#### Scenario: Runtime file change does not change the key
- **WHEN** only an excluded runtime file such as `src/app/etc/env.php` changes between two runs
- **THEN** both runs use the same vendor cache key and the second run reuses the complete entry

### Requirement: Source worktree is unchanged
Preparation, including failures caused by unreadable inputs, SHALL NOT change the source worktree's content, ownership or permissions.

#### Scenario: Worktree after protected-file preparation
- **WHEN** the worktree's file hashes, modes and owners are recorded before and after a successful or failed preparation
- **THEN** both recordings are identical
