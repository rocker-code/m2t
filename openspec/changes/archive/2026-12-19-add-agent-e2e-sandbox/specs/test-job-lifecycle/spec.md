# Spec Delta

## ADDED Requirements

### Requirement: Protect serving E2E selections across commands
Worktree lifecycle operations SHALL treat a serving E2E selection as active after CLI exit. Generic cleanup SHALL preserve active or unverifiable E2E resources. Only confirmed `e2e down` for the exact worktree and ID SHALL be able to retire a serving selection. Existing worktree-wide consent and ownership rules SHALL continue to apply to idle environments.

#### Scenario: Client between requests
- **WHEN** a sandbox still serves HTTP but no CLI command holds its lock and the caller requests garbage collection or unscoped down
- **THEN** GC preserves the selected active environment and unscoped down fails busy before deleting any selected resources
- **AND** the agent can still discover the same endpoint through E2E status

#### Scenario: Scope boundaries
- **WHEN** an integration or functional GraphQL reset or scoped down runs with a neighboring E2E selection, even with the same token
- **THEN** it leaves the E2E listener and data intact, and E2E cleanup likewise preserves the other scopes
