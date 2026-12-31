# Spec Delta

## MODIFIED Requirements

### Requirement: Distinct release variants
Each validation and protected build SHALL derive the unique image set from the candidate's validated policy, separate local coordinates by variant and revision, and build or verify each owned Linux amd64 image once per context.

#### Scenario: B1 Runtime inspection
- **WHEN** policy revision 2 selects php83, php84 and php85 across the three supported bases
- **THEN** each non-root runtime passes checks for its PHP minor, required extensions, limits, Composer 2.10, tools, notices and runtime-only contents without host PHP or bundled PHPUnit

#### Scenario: B2 Shared services
- **WHEN** profiles share opensearch3 and upstream services
- **THEN** one Minimum runtime passes archive integrity and startup checks and each shared ID resolves to one digest, with DB, broker and cache supplied upstream

## ADDED Requirements

### Requirement: Release-specific Magento policy verification
New packages SHALL use the reviewed Magento policy schema 2 revision 2 and catalog schema 2 with integer `matrix_revision` 2. Both public scripts MUST verify the complete expected policy and catalog for the approved release version and full source revision before executing downloaded code. An archive MUST NOT select its own verification rules.

#### Scenario: V9 Download the original catalog release
- **WHEN** install or update selects approved `v0.4.3` at `bbb322105900cb0480b5aab035828d6e147677a6` by exact pin or as the latest stable
- **THEN** both entry points accept its original policy schema 1 revision 1 and complete schema 2 catalog with `matrix_revision` 1 after full package verification
- **AND** installation remains free of Docker calls and preserves that release's exact-version behavior

#### Scenario: V9 Upgrade an installed catalog release
- **WHEN** a verified `v0.4.3` installation updates to the new policy, repeats the update or explicitly rolls back
- **THEN** the active CLI and skills switch together to the selected verified package, preserving the old installation and project files
- **AND** the new package resolves `2.4.8-p4` as `m248`; a rollback restores the original policy

#### Scenario: V9 Reject unauthorized combinations
- **WHEN** the old catalog policy is offered for another version or commit, the new policy is offered for the original `v0.4.3`, or any policy field, fixture, variant, catalog revision or type disagrees with the reviewed release
- **THEN** verification fails before package dispatch even if archive checksums are consistent, without falling back to an older inventory
- **AND** a failed update or damaged prior installation leaves the active installation in place
