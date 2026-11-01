# graphql-functional-sandbox Specification

## Purpose
Keeps Magento's HTTP functional installation and mutable data isolated, current and recoverable across repeated GraphQL test runs without touching the source worktree.

## Requirements

### Requirement: Isolated functional runtime
Each functional sandbox SHALL use its own Magento HTTP runtime, mutable filesystem and database, separate from integration and from other worktrees or jobs. The source worktree SHALL remain read-only; services SHALL NOT publish host ports or silently use external production/development endpoints.

#### Scenario: Two worktrees and integration
- **WHEN** GraphQL runs in two worktrees while an integration test runs before or afterward
- **THEN** functional and integration data, configurations and artifacts remain isolated, and `m2t test` continues to work without changed cleanup behavior

#### Scenario: Host source integrity
- **WHEN** a functional run prepares, executes, resets or tears down
- **THEN** the original worktree's content, ownership and permissions are unchanged except for reports explicitly requested on the host

### Requirement: Automated safe installation
The sandbox SHALL prepare Magento and required application services on its first run using an explicitly selected project test configuration; it SHALL generate credentials/configuration inside the sandbox and SHALL reject missing or unsafe preparation inputs rather than importing unknown data or connecting to external services.

#### Scenario: Fresh Rancho installation
- **WHEN** the selected Rancho worktree has the versioned test dump and environment template and no valid functional installation
- **THEN** the sandbox prepares its own functional database, configuration, cache/search/queue services, Magento setup and HTTP runtime without host PHP/Composer or a manual hosts-file edit

#### Scenario: Missing or unsafe project inputs
- **WHEN** the selected project configuration is absent, has unresolved values, references unapproved external endpoints or relies on production secrets
- **THEN** preparation fails with a specific diagnostic before using that installation

### Requirement: Validated reuse and change detection
The sandbox SHALL reuse installation, running services and valid dependencies on unchanged repeated runs, and SHALL update or invalidate the affected state when changes can alter the installed application. A completion marker SHALL be committed only after its phase succeeds and integrity is confirmed.

#### Scenario: Unchanged repeat
- **WHEN** a successful run is followed by the same application and valid functional state
- **THEN** the next run refreshes source as needed but skips Composer, dump import, Magento installation, full DI compilation and full reindex, explaining the reused phases

#### Scenario: Business or test code edit
- **WHEN** a PHP business file or selected test changes between runs
- **THEN** PHPUnit and the HTTP process use the new code on the next run without requiring a Magento reinstall solely for that edit

#### Scenario: Installed-state inputs change
- **WHEN** a dependency, schema/patch, module/configuration, DI, dump, runtime image or other installation-relevant input changes
- **THEN** the sandbox detects the change and applies a safe update or invalidates and rebuilds the affected functional state before testing, logging its reason

### Requirement: Deterministic data hygiene
The sandbox SHALL verify that fixtures and data persisted through HTTP do not contaminate a subsequent independent execution. If cleanup cannot be established, it SHALL restore a known clean functional state or fail closed before reuse; it SHALL NOT treat `TESTS_CLEANUP=enabled` alone as evidence of database cleanup.

#### Scenario: Fixture and HTTP mutation on repeat
- **WHEN** a GraphQL test creates fixture data and performs an HTTP mutation and the same test runs again
- **THEN** the next run observes a clean initial state and produces the same result without a duplicate fixture or leaked mutation

#### Scenario: Unproven or interrupted cleanup
- **WHEN** fixture rollback fails, a run is interrupted or mutable state cannot be proven clean
- **THEN** the functional state is quarantined until restored from a verified clean baseline or rebuilt; stale state is never marked reusable

### Requirement: Partial-state recovery
The sandbox SHALL detect missing database contents, container restarts, incomplete installation and failed update markers and recover deterministically or provide an actionable reset instruction. It SHALL NOT silently trust a marker after its backing state disappears.

#### Scenario: Database lost after restart
- **WHEN** a database on tmpfs is emptied while a functional completion marker still exists
- **THEN** the next run invalidates the marker, re-prepares safely or fails with explicit recovery guidance before serving tests

#### Scenario: Preparation interrupted
- **WHEN** setup stops before all required checks pass
- **THEN** no successful installation marker is left and the next run repairs or resets the incomplete sandbox without blind repeated retries
