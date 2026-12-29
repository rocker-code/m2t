## ADDED Requirements

### Requirement: Distinct release variants
Each validation and protected build SHALL derive the unique image set from the candidate's validated policy, separate local coordinates by variant and revision, and build or verify each owned Linux amd64 image once per context.

#### Scenario: B1 Runtime inspection
- **WHEN** revision 1 selects php83, php84 and php85
- **THEN** each non-root runtime passes checks for its PHP minor, required extensions, limits, Composer 2.10, tools, notices and runtime-only contents without host PHP or bundled PHPUnit

#### Scenario: B2 Shared services
- **WHEN** profiles share opensearch3 and upstream services
- **THEN** one Minimum runtime passes archive integrity and startup checks and each shared ID resolves to one digest, with DB, broker and cache supplied upstream

### Requirement: Complete release image catalog
Each new package SHALL carry a checksum-covered schema 2 catalog bound to the full release revision with exactly one trusted immutable Linux amd64 reference per selected ID. Publication MUST verify the complete candidate before writes and verify public images before completion.

#### Scenario: B3 Invalid evidence
- **WHEN** any ID is missing, duplicated, unexpected or empty, schema is unknown, repository, platform, digest, label or attestation disagrees, or smoke or required security checks fail
- **THEN** the candidate fails without advertising a partial catalog or advancing channels

#### Scenario: B4 Isolated validation and protected retry
- **WHEN** ordinary validation runs or an eligible protected tag retries interrupted publication
- **THEN** validation has no publication access and only the protected run can resume missing writes from verified original artifacts with unchanged tag, revision and coordinates
- **AND** delivery success requires anonymous verification of both assets and every selected digest, with any failure reported as incomplete

### Requirement: Transitional installed evidence
The release SHALL preserve schema 1 approval, legacy pair verification and the installed 2.4.9 proof while exposing all matrix targets independently.

#### Scenario: B5 Installed candidate
- **WHEN** a catalog package is installed and the pinned GraphQL fixture runs
- **THEN** the PHP 8.4 runner and live Minimum match the approved pair and the receipt binds this attempt to the full candidate even if image acquisition occurs during initialization
- **AND** a wrong live identity or stale receipt blocks completion and existing supported releases remain installable
