# worktree-snapshot-boundaries Specification

## Purpose
Defines which worktree entries the m2t preparation phases (vendor build, integration snapshot and GraphQL snapshot) copy from a read-only checkout, which host runtime files they never read, and how unreadable required inputs fail without leaving reusable partial state.

## Requirements

### Requirement: Host runtime files are never read by preparation
Vendor build and test snapshots SHALL exclude project-root `.env` and `auth.json` and, relative to the selected Magento root, `app/etc/env.php`, `auth.json`, `.env`, `nginx.conf`, `dev/tests/integration/etc/install-config-mysql.php` and `dev/tests/api-functional/config/install-config-mysql.php`. They SHALL NOT read or copy these files. Their mode, owner and presence SHALL NOT affect any phase.

#### Scenario: Protected runtime files with readable inputs
- **WHEN** the worktree has `app/etc/env.php` and `nginx.conf` under its Magento root in mode 600, owned by another user, and all required inputs are readable
- **THEN** the vendor build completes and writes its completion marker, and the integration and GraphQL snapshots complete, so the run reaches PHPUnit

#### Scenario: Excluded files are absent from every output
- **WHEN** any listed runtime file exists and a phase completes for `src`, `.` or a nested application
- **THEN** the file is absent from the vendor cache entry and instance snapshot, and phase output and logs omit its content

#### Scenario: Selected root changes
- **WHEN** an initialized worktree switches application roots
- **THEN** stale runtime copies cannot become visible at the previous or new location, and paths in a different application cannot supply the selected configuration

### Requirement: Versioned inputs are preserved
Every worktree entry within the selected copy scope outside the runtime catalog and other exclusions (`vendor`, `generated`, `var`, integration `tmp`, `.git`, and integration's separately deployed `app/code/Magento`) SHALL be copied unchanged. This includes versioned templates, selected suite sources, `*.dist`, `*.sample`, `app/etc/config.php` and files needed by project Composer scripts or plugins.

#### Scenario: Composer script reads a versioned file
- **WHEN** `composer install` runs a root script or plugin that reads a versioned file under the configured Magento root
- **THEN** the vendor build finds that file with its versioned content and installation succeeds

#### Scenario: Templates remain available to sandbox generators
- **WHEN** GraphQL synchronizes an initialized checkout with a project-level test template and suite-relative native or custom installation and XML sources
- **THEN** those selected inputs reach the isolated generators and only those generators produce the sandbox's effective `env.php`, XML and installation settings
- **AND** dependency preparation and other test scopes do not acquire GraphQL credentials

#### Scenario: Source changes during synchronization
- **WHEN** a unit, integration or GraphQL snapshot contains project settings, selected XML or an applicable installation source differing from the validated selection
- **THEN** the run rejects that snapshot before using the changed inputs, without publishing reusable evidence for the mismatched selection or altering the worktree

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
Dependency identity SHALL be versioned and cover Composer directory, manifest, lock, immutable runner, fixed install options, tracked local install inputs and materialized path-package content. Runtime secrets SHALL remain excluded. Only complete immutable revisions SHALL be reused; opaque local script/plugin effects SHALL NOT be shared across worktrees by manifest/lock equality alone. Installed-state reuse does not promise a new remote audit.

#### Scenario: Runtime file change does not change the key
- **WHEN** only an excluded runtime file such as `src/app/etc/env.php` changes between two runs
- **THEN** the dependency identity is unchanged and the second run reuses the complete prepared revision without reading that runtime secret

#### Scenario: Ordinary source change
- **WHEN** business or test PHP changes outside tracked install inputs and local path-package content
- **THEN** source is refreshed for the tool without changing dependency identity solely for that edit

#### Scenario: Different local packages in matching manifests
- **WHEN** worktrees have identical manifests/locks but different local path-package bytes or resolved targets
- **THEN** their dependency identities differ and neither receives the other's materialized package

#### Scenario: Legacy dependency cache
- **WHEN** a volume has only a legacy three-input key and old completion marker
- **THEN** it is preserved for legacy consumers but is not silently adopted as a new-format prepared revision without the new identity evidence

#### Scenario: Concurrent change during preparation
- **WHEN** manifest, lock or tracked local package inputs change while source is copied or dependencies are prepared
- **THEN** M2T fails or restarts preparation before publishing or executing against a mismatched revision

### Requirement: Source worktree is unchanged
Preparation, including failures caused by unreadable inputs, SHALL NOT change the source worktree's content, ownership or permissions.

#### Scenario: Worktree after protected-file preparation
- **WHEN** the worktree's file hashes, modes and owners are recorded before and after a successful or failed preparation
- **THEN** both recordings are identical
