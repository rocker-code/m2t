# Spec Delta

## MODIFIED Requirements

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
