# Spec Delta

## MODIFIED Requirements

### Requirement: Interruption-safe exec finalization
`m2t exec` SHALL attempt bounded invocation cleanup on normal and catchable termination, preserving captured output and original failure/interrupt status. It SHALL distinguish verified disposable helpers from persistent runners, stopping only attributed invocation processes in persistent runtimes. Uncatchable termination SHALL be reconciled only under proven-orphan and attributed-process rules.

#### Scenario: Container name collision or unverified launch
- **WHEN** a different helper container already uses the intended invocation-container name, or launch fails without a verifiable newly created container identity
- **THEN** exec reports failure and never force-removes that container by name

#### Scenario: Verified container interruption
- **WHEN** an interrupted tool runs in an invocation-scoped helper whose immutable container identity and invocation ownership were verified
- **THEN** cleanup targets that helper by verified identity and preserves any replacement, persistent runner or unrelated container sharing its former name

#### Scenario: Caught signal during preparation
- **WHEN** a catchable termination signal interrupts preparation after disposable scratch was created
- **THEN** the CLI attempts cleanup of that invocation-owned scratch and returns an interruption status without deleting shared dependencies or persistent environments

#### Scenario: Caught signal during a running tool
- **WHEN** a catchable termination signal interrupts an active exec tool
- **THEN** the CLI stops only its attributed invocation processes or its verified invocation-scoped helper, never the persistent runner, and retains the interruption status and available native output in its host log

#### Scenario: Unverifiable persistent invocation
- **WHEN** the process identity or liveness of an interrupted tool inside a persistent runner cannot be verified
- **THEN** M2T preserves the runner and blocks workspace reuse or deletion until reconciliation, rather than stopping the entire container or claiming cleanup succeeded

#### Scenario: Normal failure with cleanup failure
- **WHEN** the tool exits nonzero and subsequent invocation cleanup fails
- **THEN** both errors are recorded with bounded caller diagnostics and the original nonzero tool status remains authoritative

#### Scenario: Verified resource changed before cleanup
- **WHEN** a previously verified scratch volume, helper container or invocation process no longer matches its recorded identity
- **THEN** cleanup preserves the current resource and reports the mismatch instead of deleting or signalling a replacement

### Requirement: Explicit source and Git access
Default execution SHALL use an isolated writable execution copy of current source without access to the original worktree or Git metadata. Persistent workspace reuse SHALL NOT retain tool edits in later commands. `--write` SHALL grant host project writes under the host UID/GID, with vendor read-only. `--git` SHALL grant Git context read-only, or writable only with `--write`, including linked worktrees. No mode SHALL automatically stage, commit, chmod or chown the worktree.

#### Scenario: Default copy versus authorized edit
- **WHEN** a tool edits a file in default mode and the same tool runs with `--write`
- **THEN** the default edit stays inside isolated execution storage, whereas the explicitly writable run updates the selected host file under the caller's UID/GID and does not write shared vendor

#### Scenario: Linked-worktree Git metadata
- **WHEN** a linked worktree stores `.git` as a file pointing outside its source root and the operator supplies `--git`
- **THEN** Git commands see that worktree's HEAD, index and common repository correctly; without `--git` the process cannot read that Git context

#### Scenario: Git permissions match access mode
- **WHEN** a Git-aware command attempts to modify the index in isolated mode or with `--write` alone, versus with both `--write --git`
- **THEN** only the latter grants writable Git metadata; the first two do not change the host index or shared Git metadata

#### Scenario: Authority does not persist between commands
- **WHEN** exec with `--write --git` is followed by exec without those flags
- **THEN** the later process has neither writable host source nor Git access inherited from the earlier command

### Requirement: Compatible dependency preparation without Magento services
Project-dependent exec SHALL reuse the environment's complete installed vendor when its tracked dependency revision is unchanged, including Magento plugins. It SHALL prepare a new revision on relevant input change or explicit vendor reset, without using host vendor. It SHALL reuse available PHP infrastructure without starting heavy Magento services solely for tool execution. Lockless tools SHALL remain supported; missing required dependencies SHALL fail.

#### Scenario: Proven-compatible non-path cache reused, changed lock invalidates
- **WHEN** a locked project runs twice with a complete prepared vendor and unchanged tracked inputs, then changes its lock or runner image
- **THEN** the second run reuses the installed revision without Composer install and the changed lock/image selects or builds another revision

#### Scenario: Local-input-dependent script or plugin without a path repository
- **WHEN** an install script or plugin consumes a mutable local file and that file changes
- **THEN** tracked install inputs invalidate the revision automatically; opaque custom inputs require the documented explicit vendor reset, and unchanged revision reuse is not presented as fresh-install equivalence

#### Scenario: Same-project path package changes without a lock change
- **WHEN** a local path repository's files or resolved target change without changing manifest or lock
- **THEN** preparation produces an updated materialized vendor and the second tool observes the updated package rather than the old cached copy

#### Scenario: Distinct projects with matching manifests and path repositories
- **WHEN** two projects have identical manifests and locks but different bytes in local path repositories
- **THEN** each tool observes its own package and cannot use the other's incompatible prepared revision

#### Scenario: No lock and no Magento
- **WHEN** a standalone Composer project without a lock runs a vendor-independent PHP or Composer validation command
- **THEN** no dependency install or Magento service startup is required and host vendor remains masked

#### Scenario: Broken dependency preparation
- **WHEN** a required install fails or leaves an incomplete revision
- **THEN** no completion receipt is published, the tool does not run, and the existing preparation failure status is retained

#### Scenario: Magento plugin and unchanged repeat
- **WHEN** PHPCS or GrumPHP is run twice with unchanged tracked installation inputs and the Magento dependency-audit plugin is installed
- **THEN** the tool runs twice but Composer install runs once; the warm run neither queries remote metadata as an install prerequisite nor claims an audit occurred

## ADDED Requirements

### Requirement: Persistent exec environment without implicit application setup
Full-path exec SHALL prepare or reuse the selected environment's PHP and dependency layer while keeping each invocation's access grants and writable scratch isolated. It SHALL leave the environment available after completion and SHALL NOT infer a need for Magento setup upgrade, database import or index rebuild from arbitrary tool argv.

#### Scenario: Existing test environment
- **WHEN** exec is invoked after an integration or GraphQL environment prepared the same dependency revision
- **THEN** it reuses that preparation without reinstalling vendor, altering test database state or inheriting administrative credentials from preparation

#### Scenario: Fresh tool-only environment
- **WHEN** PHPCS is the first command for a worktree
- **THEN** only the PHP/dependency layer is prepared, remains available afterward, and no Magento database installation is performed

### Requirement: Persistent resources are not invocation cleanup targets
Exec finalization and legacy orphan recovery SHALL distinguish invocation-owned scratch/processes from persistent environments, database services and prepared vendors. Completion, failure or interruption SHALL stop only the invocation's verified processes and discard its scratch without tearing down persistent resources or another command's processes.

#### Scenario: Interrupted command inside persistent runtime
- **WHEN** a tool running in a persistent runtime is interrupted
- **THEN** its attributed process is stopped with the original interruption status retained, while the runner and shared database remain available and no container-wide stop kills another invocation

#### Scenario: Legacy orphan recovery near persistent resources
- **WHEN** bounded orphan recovery encounters a persistent environment, vendor or shared database volume
- **THEN** it preserves those resources regardless of age and applies disposable-resource recovery only to verified invocation-owned candidates
