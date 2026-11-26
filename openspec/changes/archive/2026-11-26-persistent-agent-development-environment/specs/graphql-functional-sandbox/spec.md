# Spec Delta

## MODIFIED Requirements

### Requirement: Isolated functional runtime
Each functional sandbox SHALL retain its own HTTP runtime, mutable filesystem and logically separate database from integration and other worktrees/jobs. Its database SHALL reside on M2T's shared durable MariaDB service with scope-restricted credentials. Source SHALL remain read-only; services SHALL NOT publish host ports or silently use external production/development endpoints.

#### Scenario: Two worktrees and integration
- **WHEN** GraphQL runs in two worktrees while an integration test runs before or afterward
- **THEN** one compatible MariaDB service hosts separate owned databases, while functional and integration data, configurations and artifacts remain isolated and scope-specific cleanup preserves the other scopes

#### Scenario: Host source integrity
- **WHEN** a functional run prepares, executes, resets or tears down
- **THEN** the original worktree's content, ownership and permissions remain unchanged except for reports explicitly requested on the host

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
