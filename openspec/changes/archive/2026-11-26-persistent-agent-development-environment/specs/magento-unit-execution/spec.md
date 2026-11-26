# Spec Delta

## MODIFIED Requirements

### Requirement: Service-free, isolated current code
The unit command SHALL use current source, including uncommitted edits, in its own writable execution workspace while preserving the host worktree, Git index and permissions. It SHALL reuse the environment's PHP/dependency preparation, discard invocation-specific mutations, and SHALL NOT start Magento installation, MariaDB, OpenSearch, RabbitMQ or Valkey or consume another scope's mutable sandbox.

#### Scenario: Repeated run after an uncommitted edit
- **WHEN** a test is edited or added without a commit and the same command is repeated
- **THEN** the second invocation runs the new code, not a stale snapshot, and neither invocation writes into the original worktree

#### Scenario: Distinct worktrees and no heavy services
- **WHEN** two worktrees with different test code are selected in successive or concurrent unit runs
- **THEN** each run executes its own source without cross-contamination, and neither brings up integration/GraphQL services or reuses their mutable sandbox

#### Scenario: Cleanup after interruption or failure
- **WHEN** PHPUnit fails, preparation fails or the operator interrupts a run
- **THEN** M2T stops that invocation's attributed process and cleans its scratch without deleting the persistent environment, another run's resources or the original worktree

### Requirement: Compatible dependency reuse and credential boundary
Unit SHALL reuse the environment's complete installed dependency revision for unchanged tracked inputs, including manifest, lock, runner and local path packages. Incompatible or incomplete dependencies SHALL be prepared separately before execution. The final test process SHALL receive neither Composer credentials, database administration credentials, host credential mounts nor Docker socket access.

#### Scenario: Cache hit and incompatible lock
- **WHEN** one unit run completes and repeats with unchanged tracked inputs, then repeats after a lock or image change
- **THEN** the warm run reuses prepared dependencies without install and the changed inputs select or prepare a new compatible revision

#### Scenario: Preparation cannot complete
- **WHEN** credentials are missing for a required build or dependency platform requirements cannot be met
- **THEN** M2T reports the existing distinct vendor/platform preparation failure and does not start PHPUnit or claim tests passed

#### Scenario: Exec prepared dependencies first
- **WHEN** exec prepared the same dependency revision before a unit invocation
- **THEN** unit uses that installed revision without installing it again or importing exec's mutable scratch
