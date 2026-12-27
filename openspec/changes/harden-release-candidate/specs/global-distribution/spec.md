# Spec Delta

## ADDED Requirements

### Requirement: Runtime-only stock runner
The stock runner SHALL ship the non-root PHP 8.4 CLI runtime, its Magento extensions, Composer 2 and the existing execution tools and notices. Its distributed layers SHALL exclude the extension installer, C/C++ build toolchain, PHP development files and development packages such as `linux-libc-dev`.

#### Scenario: Runtime works without build dependencies
- **WHEN** the stock runner executes the existing tool and Magento fixtures
- **THEN** PHP modules including Redis and OPcache load with the expected configuration, and Composer, snapshot, database, process control, Git and SSH tools work under the existing access restrictions
- **AND** the image inventory and layer contents confirm the build tools and headers are absent

#### Scenario: Custom coverage image
- **WHEN** an operator needs a coverage driver
- **THEN** the stock image still fails the explicit coverage prerequisite before running the tool
- **AND** a compatible custom image built separately with enabled PCOV passes that prerequisite and runs the existing hook via `M2T_RUNNER_IMAGE`

### Requirement: Candidate attestation subjects
For both images the producer SHALL verify the OCI index binding and require each SPDX and SLSA statement to identify the exact Linux amd64 runtime manifest by SHA-256 before accepting a staged candidate or writing its images. A subject digest alone SHALL NOT establish builder identity.

#### Scenario: New or reused candidate
- **WHEN** a new local export or a digest-preserved copy has intact blobs, one supported runtime, bound attestations and matching statement subjects
- **THEN** reviewers can trace each accepted predicate to that runtime and distinguish the image index and the configuration ID used for scans

#### Scenario: Invalid evidence despite a valid index link
- **WHEN** a required subject is missing, empty, malformed or names a different digest, even alongside a matching subject or another valid statement
- **THEN** validation fails before registry writes and the producer does not repair the attestation or reuse an approval for changed bytes

### Requirement: Evidence for an OS-only search refresh
An OS-only security refresh of Minimum SHALL require a verified package fix, a new immutable recipe revision and comparative evidence that the lightweight runtime is preserved. The producer SHALL stop and report any risk of harmful customization or performance regression.

#### Scenario: Compatible OS correction
- **WHEN** a verified Ubuntu fix is accepted after comparison against the previous recipe
- **THEN** the new recipe and image identities receive fresh review and leave the prior coordinate intact
- **AND** OpenSearch Minimum 3.10.0, archive checksum, jars, bundled JDK, settings, equal 128 MiB default heap, two CPUs, JIT, G1, default caches and empty plugin set remain unchanged

#### Scenario: Unsafe or unproven correction
- **WHEN** a suggested fix would change the distribution or tuning, or measurements are missing, inconclusive or show degradation
- **THEN** the producer retains the original recipe, reports the unresolved risk and withholds qualification pending review

### Requirement: Candidate-specific redistribution and security evidence
Composition review SHALL identify the exact package and images, account for security and license findings and coverage gaps, and verify notices and actual recipient access to required corresponding source and modifications or a permitted valid offer. Unresolved obligations SHALL block operator approval.

#### Scenario: Review of a complete candidate
- **WHEN** an operator evaluates one preparation attempt
- **THEN** private evidence links the revision, package checksum and image identities to component versions, findings, decisions, license terms, notice locations and applicable source delivery methods, verification and deadlines
- **AND** the public handoff remains limited to the existing two assets

#### Scenario: Scans succeed with incomplete evidence
- **WHEN** scans complete but security disposition, attribution, rights, privacy checks or required source access remain unresolved
- **THEN** the review records the gaps, the operator withholds approval and the candidate remains unpublished
