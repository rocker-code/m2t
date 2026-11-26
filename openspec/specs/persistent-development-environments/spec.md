# persistent-development-environments Specification

## Purpose

Provides lean persistent development environments for agents, reusing prepared dependencies and services while isolating each worktree's mutable test state and avoiding unnecessary installation work.

## Requirements

### Requirement: Stable environment ownership
M2T SHALL identify environments by project, canonical worktree path and optional job identity. Different worktrees or explicit job identities SHALL NOT share mutable workspaces, generated configuration or test databases. Names SHALL be deterministic, bounded and collision-checked.

#### Scenario: Worktrees with identical directory names
- **WHEN** two projects or worktrees have the same directory basename
- **THEN** their generated resource and database identities differ and each command selects its own environment rather than the most recently used one

#### Scenario: Repeated job and independent jobs
- **WHEN** the same identity is selected again or another job token is selected for the same checkout
- **THEN** the former reuses its prepared environment under locking and the latter has separate mutable test state

### Requirement: Lazy persistent environment preparation
Commands SHALL create or start only the runtime components they require and reuse valid prepared components. Successful execution or interruption of a command SHALL NOT tear down the environment. Repeated tool invocations SHALL use current source without repeating dependency installation solely because another command started.

#### Scenario: First and second PHPCS invocation
- **WHEN** PHPCS runs twice in a Magento worktree with unchanged installation inputs
- **THEN** the first prepares PHP and dependencies, the second reuses them without Composer install, and neither starts MariaDB, search, queues or HTTP solely for PHPCS

#### Scenario: Test following tool execution
- **WHEN** integration or GraphQL tests run after dependencies were prepared by exec
- **THEN** compatible dependencies are reused and only the additional required application services and test state are prepared

### Requirement: Shared durable database service
M2T SHALL reuse one owned MariaDB service per executor installation and compatible server configuration, with durable storage surviving container restart and machine reboot. It SHALL NOT adopt a developer or production database. Incompatible server requests SHALL fail with guidance rather than replace an existing shared service or silently upgrade its data.

#### Scenario: Multiple worktrees and scopes
- **WHEN** integration and GraphQL run across two worktrees with compatible database requirements
- **THEN** one MariaDB server hosts their separate databases instead of starting a server for every worktree or scope

#### Scenario: Restart and reboot
- **WHEN** the database container is stopped and started, recreated with the same owned volume, or the machine reboots
- **THEN** existing databases and ownership persist and the next command validates and resumes them without importing or installing solely because of the restart

#### Scenario: Incompatible database image
- **WHEN** a worktree requests a database image or server configuration incompatible with the existing shared service
- **THEN** M2T refuses that preparation without changing the service, its volume or existing databases

### Requirement: Database isolation within the shared service
Each project/worktree/scope/job SHALL have a separate owned database and restricted account. Integration and GraphQL SHALL NOT use the same database. Runtime tools and SQL access SHALL NOT receive shared-server administrative credentials or privileges to another environment's database.

#### Scenario: Cross-database access
- **WHEN** a selected runtime or SQL command attempts to write another scope's or worktree's database
- **THEN** database grants deny the operation and the other database remains unchanged

#### Scenario: Ambiguous database ownership
- **WHEN** a requested name exists without matching ownership or its identity cannot be verified
- **THEN** provisioning, reuse and deletion fail without adopting or modifying that database

### Requirement: Phase-specific successful preparation
M2T SHALL track successful dependency, installation, upgrade, DI and index preparation independently against their relevant inputs and backing state. Completion SHALL be recorded only after success. Unchanged valid phases SHALL be skipped; failure, interruption or missing backing state SHALL prevent false reuse and expose a targeted recovery reason.

#### Scenario: Ordinary code edit
- **WHEN** only business PHP or a test changes, without changing installation-relevant inputs
- **THEN** subsequent commands see the edit without Composer install, Magento installation, dump import, setup upgrade, full DI compilation or full reindex solely for that edit

#### Scenario: Schema or module change
- **WHEN** module enablement, declarative schema, schema/data patches or module setup inputs change
- **THEN** the affected test installation is updated before application-dependent execution, without upgrading another worktree's or scope's database

#### Scenario: Tool execution with pending application upgrade
- **WHEN** a dependency refresh leaves an application upgrade pending and PHPCS or GrumPHP is invoked through exec
- **THEN** M2T prepares the tool's dependencies but does not automatically run setup upgrade merely to execute that tool

#### Scenario: DI input change
- **WHEN** DI configuration or constructor signatures change in an installed application
- **THEN** affected generated state is invalidated or regenerated before application use without reinstalling dependencies or importing a database solely for that change

#### Scenario: Interrupted installation or lost database
- **WHEN** preparation is interrupted, fails, or a recorded database has disappeared
- **THEN** M2T never reports that phase as reusable and either repairs only the affected state safely or reports the specific reset needed

### Requirement: Installed dependency lifecycle
A prepared dependency revision SHALL remain reusable without rerunning installation-time repository audits. Changes to manifest, lock, runner identity, effective Composer options or local path-package content SHALL select a new revision. Known local install inputs SHALL be tracked; opaque script/plugin inputs SHALL be documented as requiring explicit vendor reset when changed.

#### Scenario: External package metadata changes
- **WHEN** remote repository versions change while an installed environment and its tracked inputs remain unchanged
- **THEN** ordinary tool execution reuses its vendor without rerunning Composer or claiming a fresh dependency audit was performed

#### Scenario: Local package changed without lock change
- **WHEN** a local path package changes bytes or its resolved in-project target changes while the lock remains unchanged
- **THEN** the previous materialized vendor is not reused and the tool sees the updated package

#### Scenario: Opaque custom install input
- **WHEN** a project changes a file consumed by an arbitrary custom install script or plugin that is outside automatic input tracking
- **THEN** documentation requires an explicit vendor reset, and M2T describes reuse as installed-state reuse rather than proof of equivalence to a new clean install

### Requirement: Generated local test configuration
M2T SHALL generate private, non-versioned PHPUnit XML, installation configuration and runtime settings for each selected environment from its chosen project templates. It SHALL preserve selected suites, filters and bootstrap behavior, override only required environment settings, and never overwrite consumer-owned configuration or expose credentials in diagnostics.

#### Scenario: Two worktree configurations
- **WHEN** tests are prepared for two worktrees
- **THEN** each generated configuration names its own database and GraphQL endpoint, remains outside versioned source and cannot accidentally select the other environment

#### Scenario: Custom project configuration
- **WHEN** the caller selects a custom PHPUnit configuration
- **THEN** its test selection, bootstrap and supported options remain effective while generated connection settings target the selected M2T environment

### Requirement: Coherent current source and mutation boundaries
M2T SHALL refresh execution source, including uncommitted edits, before each command while preserving prepared dependencies. Commands SHALL NOT observe partially synchronized source. Mutable tool, unit, integration and GraphQL workspaces SHALL remain separated; host writes and Git access SHALL require their existing explicit flags.

#### Scenario: Tool writes before a test run
- **WHEN** an isolated exec tool edits its execution copy and an integration or GraphQL command follows
- **THEN** that unapproved edit does not contaminate the next workspace or host worktree, which uses current host source

#### Scenario: Active runtime during refresh
- **WHEN** another command requests a source refresh while the selected workspace is in use
- **THEN** it waits or fails busy under the selected lock and does not replace source or dependencies under an active process

### Requirement: Explainable reuse and preparation cost
M2T SHALL report which phases were reused or prepared and the reason for invalidation in existing bounded diagnostics and private logs. Cold/warm evidence SHALL identify runtime and input revisions, install/upgrade counts, per-phase durations and actual command outcomes without exposing secrets.

#### Scenario: Warm measured development loop
- **WHEN** PHPCS, GrumPHP and representative tests run repeatedly with fixed installation inputs and then an ordinary code edit
- **THEN** evidence shows current code execution, no additional dependency install or unnecessary setup upgrade, and measured phase durations rather than an assumed percentage improvement
