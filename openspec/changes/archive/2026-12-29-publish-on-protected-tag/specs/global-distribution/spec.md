# Global distribution delta

## MODIFIED Requirements

### Requirement: Authorized release preparation
Only admins SHALL create upstream branches or tags of any name. After deliberate setup, creation of a protected semantic version tag by push in `rocker-code/m2t` SHALL be the sole manual authorization for normal publication. Approval of a published version for installer selection SHALL mean tag authorization and verification of the existing release record.

#### Scenario: Candidate composition and proof
- **WHEN** a new eligible tag passes tests and the exact package and images verify
- **THEN** publication proceeds automatically without an actor permission lookup, policy reader, reviewer, code, variable edit, local decryption or routine rerun
- **AND** only the publication stages receive their required write privileges, with completion and channel writes gated by installed consumer proof

#### Scenario: Ordinary validation
- **WHEN** a PR, branch push including a merge to main, manual validation, fork or unprotected tag runs
- **THEN** validation has no publication privileges and performs no publication

#### Scenario: Upstream creation and fork contributions
- **WHEN** an external contributor creates a branch and version tag in a fork and submits a PR
- **THEN** upstream creation remains restricted to admins, the fork tag cannot publish upstream and the PR can pass the required read-only `test` without persisted checkout credentials, release secrets or privileged jobs

#### Scenario: Revoked or unverifiable authority
- **WHEN** the original protected creation event or its live upstream tag target cannot be verified on a first attempt or retry
- **THEN** no further publication writes occur even if an earlier attempt passed

#### Scenario: Unproven authorization
- **WHEN** tag authorization is disabled or a legacy policy, approval or manual dispatch is offered without a qualifying push
- **THEN** the workflow cannot publish

#### Scenario: Invalid event or failed preparation
- **WHEN** the event is a deletion, forced push, update or invalid version, or tests or build fail
- **THEN** publication cannot start

#### Scenario: Candidate changed or expired
- **WHEN** the live tag disappears or moves, the workflow or checkout differs from the tagged revision, or run, artifact origin, validity, bytes, package checksum or image identities fail verification
- **THEN** the workflow stops before any further publication write

### Requirement: Candidate attestation subjects
For both images the producer SHALL verify the OCI index binding and require each SPDX and SLSA statement to identify the exact Linux amd64 runtime manifest by SHA-256 before accepting a staged candidate or writing its images. A subject digest alone SHALL NOT establish builder identity.

#### Scenario: New or reused candidate
- **WHEN** a new local export or a digest-preserved copy has intact blobs, one supported runtime, bound attestations and matching statement subjects
- **THEN** each accepted predicate is traceable to that runtime, distinct from the image index and configuration ID

#### Scenario: Invalid evidence despite a valid index link
- **WHEN** a required subject is missing, empty, malformed or names a different digest, even alongside a matching subject or another valid statement
- **THEN** validation fails before registry writes and the producer neither repairs the attestation nor substitutes changed bytes

### Requirement: Stable runner aliases
Only verified stable releases SHALL advance runner `:<major>.<minor>`, `:latest` or GitHub Latest. All versions SHALL require the same verification before completing a GitHub Release with exactly `m2t-<version>.tar.gz` and `m2t-release.json`, preserving existing draft notes.

#### Scenario: Verified prerelease
- **WHEN** a semantic prerelease passes verification
- **THEN** it is published explicitly as prerelease without accessing runner aliases or changing Latest

#### Scenario: Incomplete verification
- **WHEN** package, immutable runner version or short SHA, revision, version, Minimum recipe or digest labels, or consumer proof fail verification
- **THEN** completion and channel writes stay blocked

#### Scenario: Eligible stable release
- **WHEN** a verified stable version encounters only absent, older or already matching channels
- **THEN** only necessary writes occur and the workflow verifies the two assets, release state, Latest and both runner aliases by readback

#### Scenario: Conflicting stable retry
- **WHEN** the same version has a different identity or remote state is ambiguous
- **THEN** the workflow stops before changing either alias or Latest and preserves conflicting assets

#### Scenario: Older stable retry
- **WHEN** a newer channel is already present
- **THEN** the verified exact version may complete without moving either alias or Latest

#### Scenario: Public delivery
- **WHEN** publication and any eligible channel changes finish
- **THEN** success requires anonymous retrieval and verification of both assets and pulls of both official images by digest for the exact version
- **AND** a failed readback reports incomplete delivery without undoing previous writes or claiming public installation evidence

### Requirement: Recoverable installed consumer verification
After immutable publication a read-only consumer SHALL use the official installer and installed CLI against `rocker-code/m2t-magento-fixture` at the configured full revision. Completion SHALL require verified GraphQL search results and the live Minimum digest for this candidate and attempt.

#### Scenario: Failed proof and recovery
- **WHEN** proof fails after immutable publication
- **THEN** channels and release completion remain pending and an authorized retry of the original tag run reuses verified original bytes and matching immutable coordinates, repeating proof

#### Scenario: Partial publication
- **WHEN** a retry encounters interrupted delivery
- **THEN** it verifies existing effects, resumes only missing authorized writes and never replaces immutable coordinates, duplicates assets or rolls channels back

### Requirement: Operator readiness
The operator guide SHALL explain minimum one-time setup, the protected creation boundary, migration, deferred checks, simulated verification and recovery. Operators SHALL keep old approval protections intact until deliberate migration.

#### Scenario: Before enabling combined authorization
- **WHEN** the operator still uses the legacy combined approval workflow
- **THEN** the guide requires retaining its approval protections and explains why removing a reviewer cannot migrate that workflow

#### Scenario: Before enabling tag authorization
- **WHEN** setup is incomplete or only legacy approval settings change
- **THEN** unattended publication remains disabled and rehearsal cannot publish
- **AND** the guide explains how to check all-name admin creation restrictions, version immutability and bypass grants before enabling the new workflow

#### Scenario: Independent release access
- **WHEN** direct, team, app or workflow grants could independently publish on an existing tag or the access review is incomplete
- **THEN** the operator documents the exposure and blocks activation and any claim of admin-only enforcement until resolved with the owner

## ADDED Requirements

### Requirement: Release integrity and disclosure
The release SHALL retain M2T MIT terms and applicable third-party licenses and attribution. The maintainer guide SHALL describe identifying and satisfying actual redistribution obligations outside automation. Secrets, fixture details and raw logs SHALL remain private.

#### Scenario: No qualification infrastructure
- **WHEN** preparing, reporting or retrying delivery
- **THEN** no release scanner, signed baseline, per-component decision, private review report, blanket source inventory, dedicated source branch or personal offline diagnostic key is required
- **AND** summaries describe checks performed without claiming vulnerability scanning or redistribution clearance

## REMOVED Requirements

### Requirement: Candidate-specific redistribution and security evidence
**Reason**: Issue #132 defers release-time vulnerability and license analysis and automated corresponding source delivery.
**Migration**: Follow Release integrity and disclosure and retain PR/main scanning. Maintainers arrange required notices and source delivery outside automation before distributing affected binaries.
