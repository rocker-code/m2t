# graphql-functional-sandbox Specification

## Purpose
Keeps Magento's HTTP functional installation and mutable data isolated, current and recoverable across repeated GraphQL test runs without touching the source worktree.

## Requirements

### Requirement: Isolated functional runtime
Each functional sandbox SHALL retain its own HTTP runtime, mutable filesystem and logically separate database from integration and other worktrees/jobs. Its database SHALL reside on M2T's shared durable MariaDB service with scope-restricted credentials. Source SHALL remain read-only; services SHALL NOT publish host ports or silently use external production/development endpoints.

#### Scenario: Two worktrees and integration
- **WHEN** GraphQL runs in two worktrees while an integration test runs before or afterward
- **THEN** one compatible MariaDB service hosts separate owned databases, while functional and integration data, configurations and artifacts remain isolated and scope-specific cleanup preserves the other scopes

#### Scenario: Host source integrity
- **WHEN** a functional run prepares, executes, resets or tears down
- **THEN** the original worktree's content, ownership and permissions remain unchanged except for reports explicitly requested on the host

### Requirement: Automated safe installation
The sandbox SHALL prepare Magento and required application services on its first run using the selected project's GraphQL test configuration. It SHALL generate scoped credentials and effective configuration privately inside the sandbox, use only the project's synthetic key, and reject missing or unsafe inputs before importing unknown data or connecting to external services.

#### Scenario: Fresh consumer installation
- **WHEN** the selected worktree has tracked project settings, synthetic dump, environment template, installation source and functional XML and no valid functional installation
- **THEN** the sandbox prepares its own functional database, configuration, cache/search/queue services, Magento setup and HTTP runtime without host PHP/Composer, generated checkout copies or a manual hosts-file edit
- **AND** the template's fixed test key is used unchanged while database credentials remain specific to this sandbox

#### Scenario: Missing or unsafe project inputs
- **WHEN** the selected configuration is absent, has unresolved effective values, would use unapproved external endpoints or relies on production secrets
- **THEN** preparation fails with a specific diagnostic before using that installation
- **AND** no alternative dump, key, host environment file or unselected XML is used

#### Scenario: Untracked suite inputs
- **WHEN** any of the five selected GraphQL inputs is present but untracked, including a custom XML or installation source
- **THEN** `graphql` exits 78 before Docker or run registration, even if `init --json` reported the files present

### Requirement: Validated reuse and change detection
The sandbox SHALL reuse valid installed dependencies, running services and application state on repeated runs. Installation, upgrade, DI and indexing SHALL be invalidated independently by relevant input or backing-state changes, not ordinary command invocation. Successful phase receipts SHALL be recorded only after verification; data hygiene SHALL remain a separate reuse condition.

#### Scenario: Unchanged repeat
- **WHEN** a successful run is followed by the same application and valid functional state
- **THEN** the next run refreshes source as needed but skips Composer, dump import, Magento installation, setup upgrade, full DI compilation and full reindex, explaining the reused phases

#### Scenario: Business or test code edit
- **WHEN** only ordinary business PHP or a selected test changes between runs
- **THEN** PHPUnit and HTTP use the new code without dependency reinstall or Magento setup upgrade solely for that edit

#### Scenario: Installed-state inputs change
- **WHEN** dependencies, schema/patches, module configuration, DI, dump or runtime inputs relevant to a preparation phase change
- **THEN** only affected phases are updated or invalidated before testing, with an explicit reason; unrelated valid dependency or installation phases are retained

#### Scenario: Constructor signature changes
- **WHEN** a PHP edit changes a constructor signature used by generated DI
- **THEN** generated state is refreshed as needed without treating that edit alone as a dependency installation or database import trigger

### Requirement: Deterministic data hygiene
The sandbox SHALL verify that fixtures and data persisted through HTTP do not contaminate a subsequent independent execution. If cleanup cannot be established, it SHALL restore a known clean functional state or fail closed before reuse; it SHALL NOT treat `TESTS_CLEANUP=enabled` alone as evidence of database cleanup.

#### Scenario: Fixture and HTTP mutation on repeat
- **WHEN** a GraphQL test creates fixture data and performs an HTTP mutation and the same test runs again
- **THEN** the next run observes a clean initial state and produces the same result without a duplicate fixture or leaked mutation

#### Scenario: Unproven or interrupted cleanup
- **WHEN** fixture rollback fails, a run is interrupted or mutable state cannot be proven clean
- **THEN** the functional state is quarantined until restored from a verified clean baseline or rebuilt; stale state is never marked reusable

### Requirement: Partial-state recovery
The sandbox SHALL validate durable database contents and phase receipts after restarts, incomplete installation or failed updates. Restart alone SHALL NOT invalidate a valid installation. Missing or inconsistent backing state SHALL trigger targeted safe recovery or actionable reset guidance, never reuse based solely on a marker.

#### Scenario: Database lost after restart
- **WHEN** the expected database is absent or empty while an installation receipt remains
- **THEN** the next run invalidates affected state and re-prepares safely or fails with explicit recovery guidance before serving tests

#### Scenario: Preparation interrupted
- **WHEN** setup stops before all required checks pass
- **THEN** no successful installation receipt is published and the next run repairs or resets the incomplete sandbox without blind repeated retries

#### Scenario: Valid installation after reboot
- **WHEN** the machine reboots and the owned persistent database and application state remain valid
- **THEN** M2T resumes required services, regenerates transient configuration when needed and skips Magento installation, setup upgrade and source-dump import solely for the reboot

### Requirement: Fixture-compatible preinstalled GraphQL indexes
Preinstalled GraphQL sandboxes SHALL bind clean baseline validity to the current realtime mode policy for supported catalog, stock and search indexers. The sandbox SHALL verify applicable modes and materialized index state before readiness, on reuse and during recovery, while preserving modes outside that policy and keeping it local to the selected GraphQL sandbox.

#### Scenario: Native catalog fixtures on a scheduled-mode dump
- **WHEN** a fresh preinstalled GraphQL sandbox imports a dump with supported fixture indexers in scheduled mode
- **THEN** only applicable policy indexers are switched to realtime and indexes are materialized before the sandbox becomes ready
- **AND** unchanged native custom-attribute filtering and relevance search tests can find the fixture products without a per-test or per-request global reindex

#### Scenario: Clean reuse and fixture recovery
- **WHEN** the sandbox repeats a run against a compatible baseline or restores it after fixture or HTTP mutation
- **THEN** the sandbox proves the realtime policy and existing database/search integrity before re-entering readiness
- **AND** clean warm reuse does not perform a mode transition or full reindex

#### Scenario: Incompatible baseline or unverified index state
- **WHEN** an old baseline lacks the current policy, the live modes drift, or required mode or index verification fails
- **THEN** the sandbox safely rebuilds or restores the selected scope and verifies it, or stops with concise actionable recovery guidance
- **AND** an unverified state is never published or reused as ready

#### Scenario: Interrupted mode transition changes schema before mode is saved
- **WHEN** a pending GraphQL mode transition is interrupted after changing database schema but before the new mode and baseline are verified
- **THEN** the sandbox distinguishes the interrupted index operation from pending Magento setup and stops with explicit recovery guidance for the selected GraphQL token
- **AND** the next preparation does not implicitly import the source dump, run setup upgrade, admit tests or publish readiness without verified recovery

#### Scenario: Baseline proofs from different publications
- **WHEN** the stored mode policy, SQL checksum and search digest do not attest to the same baseline publication, or the search evidence alone cannot establish materialization
- **THEN** preparation, reuse and restore cannot use that evidence to publish readiness

#### Scenario: Modes outside the GraphQL policy
- **WHEN** scheduled-only exporters or other out-of-policy indexers are present, or an integration or development scope is used alongside GraphQL
- **THEN** the GraphQL preparation and scoped recovery preserve indexer modes outside the selected policy and leave other scopes unchanged

### Requirement: Private functional endpoint
Functional GraphQL SHALL use `http://m2t.test:8080/` consistently in the private effective XML, effective installation settings, Magento base URLs, allowed hosts and readiness probe. Only the selected sandbox network SHALL resolve the service for its clients. The test endpoint MUST remain unpublished. The selected source XML MUST remain unchanged.

#### Scenario: Stock source and private execution
- **WHEN** the agent selects Magento's `phpunit_graphql.xml.dist` with its distribution URL placeholder or absent protected constants
- **THEN** the runner applies and verifies the private URL, `TESTS_MAGENTO_INSTALLATION=disabled`, `TESTS_CLEANUP=enabled`, `TESTS_GLOBAL_CONFIG_DIR=../../../app/etc` and a `TESTS_INSTALL_CONFIG_FILE` resolving to the private functional installation file before use
- **AND** no request reaches the placeholder or a development endpoint, and the probe requests `/graphql` on the selected private service

#### Scenario: Ambiguous source or unsafe effective settings
- **WHEN** the selected XML is malformed, declares a DTD, repeats a protected constant or cannot yield the required private settings
- **THEN** preparation fails with a configuration error before those settings can be used for installation, HTTP access or PHPUnit
- **AND** no fallback XML is selected and no readiness is claimed

#### Scenario: Two jobs share a hostname
- **WHEN** two sandbox IDs run concurrently
- **THEN** each request reaches its own installation, neither endpoint is published to the host and neither job can select the other's database

### Requirement: Configured baseline inputs
GraphQL SHALL validate the selected paths and content of the dump, environment template, installation settings and application root before reusing prepared state. Existing baseline integrity, index policy and recovery checks MUST still pass. A change to test selection alone SHALL NOT trigger database import.

#### Scenario: Different fixture outside the original directory
- **WHEN** the configured dump changes location or bytes, the fixed key changes in the reviewed template, or the installed endpoint policy changes
- **THEN** stale installation evidence is rejected and the selected sandbox safely prepares the new inputs or gives scoped recovery guidance before serving tests

#### Scenario: Failure with incompatible data
- **WHEN** the supplied test data fails preparation or readiness checks
- **THEN** the sandbox withholds readiness, reports the failing phase and never substitutes a key or consults development settings
