# Spec Delta

## ADDED Requirements

### Requirement: Combined Minimum security recipe qualification
The producer SHALL use a new immutable recipe revision for the combined Ubuntu and `transport-grpc` Guava security correction, preserving `3.10.0-m2t.1` and the separate OS-only contract. It SHALL verify Ubuntu package fixes, verify the official Minimum 3.10.0 archive against its existing checksum and limit JAR changes to a compatible upstream Guava JRE build and its required failureaccess companion. Each replacement SHALL have an independently reviewed pinned checksum.

#### Scenario: Corrected image
- **WHEN** the candidate image is inspected and rescanned
- **THEN** the fixed packages, exactly one corrected Guava JRE and its matching failureaccess in the affected module are present and the targeted vulnerabilities are resolved
- **AND** other JARs, bundled JDK, settings, equal 128 MiB default heap, two CPUs, JIT, G1, default caches and empty plugin set remain unchanged

#### Scenario: Integrity failure
- **WHEN** any checksum fails or an expected original JAR is absent or ambiguous
- **THEN** the build fails before producing a usable replacement image

#### Scenario: Independent comparison
- **WHEN** the revised recipe is proposed for qualification
- **THEN** an independent comparison against the previous recipe must demonstrate preserved startup, memory, stability, search and indexing performance and Magento integration and GraphQL compatibility
- **AND** missing, inconclusive or degraded results, unresolved blockers or unsafe customization prevent qualification and require reporting the risk while retaining the prior coordinate
