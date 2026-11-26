# Spec Delta

## MODIFIED Requirements

### Requirement: Lifecycle operations honor scope and locks
Status, reset, down and garbage collection SHALL honor environment ownership and active locks. Unscoped down SHALL target all M2T environments of the selected worktree; explicit integration/GraphQL scope SHALL limit deletion. Operations SHALL preserve other worktrees/jobs, shared MariaDB and vendor caches by default, and historical evidence. No lifecycle operation SHALL remove Git worktree files, branches or registration.

#### Scenario: Functional reset and teardown
- **WHEN** an operator explicitly selects an idle functional sandbox for reset or down
- **THEN** only that scope/job's mutable resources, owned database and exclusive account are discarded, leaving integration, other jobs and shared dependencies intact

#### Scenario: Concurrent garbage collection
- **WHEN** garbage collection encounters an active sandbox or down encounters an active selected environment
- **THEN** garbage collection preserves it and down fails busy before deleting any selected resource rather than interrupting the execution

#### Scenario: Worktree-wide teardown
- **WHEN** the caller confirms down without a scope for one idle worktree
- **THEN** its M2T tool/unit/integration/GraphQL resources and owned databases are removed while another worktree, the shared server/volume, reusable dependency caches, Git checkout and retained run/batch evidence remain unchanged

## ADDED Requirements

### Requirement: Destructive teardown preview and consent
Down SHALL support `--dry-run` to show its exact owned-resource and database selection without mutation. Real deletion SHALL require interactive confirmation or explicit `--yes` for automation. Noninteractive execution without confirmation SHALL fail without deleting. Preview SHALL NOT start services, provision state or expose credentials.

#### Scenario: Agent previews deletion
- **WHEN** the caller runs `m2t --worktree <path> down --dry-run`
- **THEN** M2T lists only the selected worktree's owned targets, reports activity or ownership blockers and changes no runtime state

#### Scenario: No unattended destructive default
- **WHEN** down is invoked without a TTY and without `--yes`
- **THEN** it explains the confirmation requirement and deletes nothing

#### Scenario: Confirmation and changed ownership
- **WHEN** consent was obtained but ownership or target identity changes before deletion
- **THEN** M2T revalidates and refuses the mismatched deletion rather than removing by name or prefix alone

### Requirement: Retryable targeted database removal
Down SHALL verify database/account ownership before removal, retain a deletion record until cleanup succeeds and report partial failure truthfully. If shared MariaDB is unavailable, cleanup SHALL retain enough ownership information to retry later without silently dropping unrelated databases or claiming completion.

#### Scenario: Database server unavailable
- **WHEN** confirmed teardown cannot reach the shared MariaDB service to remove an owned database
- **THEN** it returns nonzero, records pending cleanup without forgetting that database, and a later retry targets only the same owned resources

#### Scenario: Removed environment used again
- **WHEN** a command runs after that environment was successfully removed
- **THEN** M2T recreates only the preparation and databases required by that command without altering the preserved Git worktree

### Requirement: Explicit dependency refresh
`m2t reset --scope vendor` SHALL invalidate prepared dependency associations for the selected worktree under exclusive environment locking without deleting shared revisions used elsewhere. It SHALL leave application phases marked for compatibility checks on next use and SHALL NOT reset databases or upgrade Magento merely to refresh a tool's dependencies.

#### Scenario: Custom install input changed
- **WHEN** the caller explicitly resets vendor after changing an opaque script/plugin input
- **THEN** the next dependency-requiring command rebuilds before use even when manifest and lock bytes are unchanged, without reusing a revision invalidated for that environment

#### Scenario: Another environment uses the same revision
- **WHEN** vendor reset targets one worktree while another is using an associated immutable vendor
- **THEN** the other environment's revision remains intact and only the selected worktree's next preparation is forced
