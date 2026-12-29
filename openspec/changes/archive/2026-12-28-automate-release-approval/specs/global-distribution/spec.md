## MODIFIED Requirements

### Requirement: Authorized release preparation
Only a protected version-tag push in `rocker-code/m2t` SHALL qualify. Only current repository admins SHALL create upstream branches or tags, initiate or retry releases, or approve publication. The designated admin SHALL be able to approve their own ready run once through a protected GitHub environment. Publication SHALL require explicit combined authorization and fresh candidate approval. The package SHALL retain MIT terms for M2T-owned code and applicable third-party notices.

#### Scenario: Candidate composition and proof
- **WHEN** checks on the package and both images pass
- **THEN** one waiting state follows a safe summary of tag, revision, candidate, changes, checks, approval code and intended source, image, release and channel writes
- **AND** approval with that code continues automatically using the same bytes without routine failure, local decryption, variable edits or reruns
- **AND** only then may the workflow obtain publication privileges and publish the approved bytes on the admin's behalf
- **AND** release completion and channel changes still require read-only installed consumer proof

#### Scenario: Ordinary validation
- **WHEN** a PR, branch push, manual validation, fork or unprotected tag runs
- **THEN** validation has no publication privileges and performs no publication

#### Scenario: Upstream creation and fork contributions
- **WHEN** a non-admin attempts upstream branch or tag creation under any name or submits a fork PR
- **THEN** upstream creation is denied and fork PRs remain possible with read-only checks, no exposed credentials and no privileged writes

#### Scenario: Revoked or unverifiable authority
- **WHEN** the initiator, current attempt requester or designated approver lacks verifiable identity or current effective repository admin permission at initiation, retry, approval or before any write
- **THEN** the workflow stops before further privileged effects even if an earlier check passed

#### Scenario: Unproven authorization
- **WHEN** policy is missing, unreadable or changed, the environment permits or uses bypass or lacks the designated required reviewer, or approval is rejected, stale, ambiguous or absent
- **THEN** publication is blocked even with a prior review or legacy variable

#### Scenario: Candidate changed or expired
- **WHEN** the run, producing or approving attempt, artifact identity, validity, bytes, tag revision, policy, baseline, fixture, package checksum, source inventory or image digests differ from the authorized record
- **THEN** no further writes occur and a rebuild can never inherit approval

### Requirement: Candidate-specific redistribution and security evidence
Qualification SHALL automatically verify package contents, both OCI graphs, SBOM and provenance subjects, current scans, license coverage, notices and corresponding sources against independently approved evidence. Unresolved obligations SHALL block approval. Raw evidence, private findings, credentials and fixture data SHALL stay out of public output and distribution.

#### Scenario: Review of a complete candidate
- **WHEN** preparing one candidate
- **THEN** private evidence links exact identities, component versions, findings, decisions, terms, notice locations, source delivery, verification and deadlines
- **AND** only safe aggregate changes and approved public identifiers appear in the summary

#### Scenario: Scans succeed with incomplete evidence
- **WHEN** evidence or trusted baseline coverage is missing, a risk is new or changed, a license is unknown, an exception expired or redistribution, attribution or privacy is unresolved
- **THEN** the maintainer receives actionable private review evidence and publication stays blocked

#### Scenario: Corresponding source delivery
- **WHEN** approval permits distribution
- **THEN** the workflow packages and verifies required sources, patches, notices, build instructions and checksums in this repository and confirms anonymous retrieval before distributing corresponding binaries
- **AND** inaccessible, incomplete or mismatched material blocks binary delivery

### Requirement: Stable runner aliases
Only verified stable releases SHALL advance runner `:<major>.<minor>`, `:latest` or GitHub Latest. All versions SHALL require the same verification before completing a GitHub Release with exactly `m2t-<version>.tar.gz` and `m2t-release.json`, preserving existing draft notes.

#### Scenario: Verified prerelease
- **WHEN** a semantic prerelease passes verification
- **THEN** it is published explicitly as prerelease without accessing runner aliases or changing Latest

#### Scenario: Incomplete verification
- **WHEN** scans, approval, package, immutable runner version or short SHA, revision, version, Minimum recipe or digest labels, or consumer proof fail verification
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

## ADDED Requirements

### Requirement: Recoverable installed consumer verification
After immutable publication a read-only consumer SHALL use the official installer and installed CLI against `rocker-code/m2t-magento-fixture` at the configured full revision. Completion SHALL require verified GraphQL search results and the live Minimum digest for this candidate and attempt.

#### Scenario: Failed proof and recovery
- **WHEN** proof fails after immutable publication
- **THEN** channels and release completion remain pending and a freshly approved retry reuses verified original bytes and matching immutable coordinates, repeating proof

#### Scenario: Partial publication
- **WHEN** a retry encounters interrupted delivery
- **THEN** it verifies existing effects, resumes only missing authorized writes and never replaces immutable coordinates, duplicates assets or rolls channels back

### Requirement: Operator readiness
The operator guide SHALL explain solo setup, replacement of separate authorizations, approval limits, private exceptions, partial recovery and a hosted rehearsal with simulated writes.

#### Scenario: Before enabling combined authorization
- **WHEN** setup or hosted proof of the single approval and safe retries is incomplete
- **THEN** combined publication remains disabled and rehearsal cannot publish

#### Scenario: Independent release access
- **WHEN** direct, team, app or workflow grants could independently publish on an existing tag or the access review is incomplete
- **THEN** the operator documents the exposure and blocks activation and any claim of admin-only enforcement until resolved with the owner
