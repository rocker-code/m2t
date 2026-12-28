# Spec Delta

## ADDED Requirements

### Requirement: Stable runner aliases
Only verified stable releases SHALL advance the runner's `:<major>.<minor>` and `:latest` aliases. Promotion of any semantic prerelease SHALL neither resolve nor write either alias. Both release types SHALL require the same verification before operator handoff.

#### Scenario: Verified prerelease
- **WHEN** a prerelease passes verification, even if older or newer stable images exist
- **THEN** promotion succeeds without accessing either alias
- **AND** the operator receives only the verified `m2t-<version>.tar.gz` bytes and `m2t-release.json` binding that package to its revision and image digests

#### Scenario: Incomplete verification
- **WHEN** the read-only consumer search receipt, scans, composition review, package, immutable runner version or short SHA tag, or runner revision, version or Minimum digest and recipe labels fail verification
- **THEN** promotion fails without changing either alias or producing an operator handoff

#### Scenario: Eligible stable release
- **WHEN** a verified stable release encounters only absent, older or already matching aliases
- **THEN** promotion updates only the aliases that need changing and verifies that both resolve to the proved runner digest before handoff

#### Scenario: Conflicting stable retry
- **WHEN** either alias points to a different digest for the same or a newer version
- **THEN** stable promotion fails before writing either alias or producing a handoff
