# sandbox-search-runtime Specification

## Purpose

Provide verified, lightweight, dedicated search for disposable Magento agent sandboxes and prevent implicit replacement of legacy search environments.

## Requirements

### Requirement: Verified Minimum distribution
M2T SHALL provide a non-root Linux amd64 image of verified official OpenSearch Minimum with its bundled JDK, writable data and logs, and bounded readiness. The installed package SHALL use the matching immutable published image reference.

#### Scenario: Authorized tag publishes a verified pair
- **WHEN** an authorized version-tag release publishes a new image
- **THEN** the versioned image, archive checksum, pinned base, digest, provenance and license/security check results are traceable
- **AND** a clean consumer with read-only access installs the exact release through the official installer and proves that the installed CLI actually runs search by the paired published digest and passes a search test before moving runner aliases advance
- **AND** PR, main and manual validation jobs do not publish images

### Requirement: Minimum is the only supported agent sandbox search
Test and GraphQL SHALL use OpenSearch Minimum 3.10.0 on supported Docker servers. The nonempty `M2T_SEARCH_HEAP` override SHALL set both initial and maximum heap; an empty value uses the default. M2T SHALL NOT offer a search profile or arbitrary alternate search image.

#### Scenario: Fresh Linux amd64 sandbox
- **WHEN** integration or GraphQL prepares a fresh selection on a Linux amd64 Docker server
- **THEN** it uses 128m default Xms and Xmx, two CPUs of Docker quota, JVM ActiveProcessorCount=2 and node.processors=2
- **AND** bundled G1GC, normal JIT, application-managed settings and default memory/swap policy remain in effect

#### Scenario: Equal heap override
- **WHEN** a valid heap override is supplied for a fresh sandbox
- **THEN** the override is applied equally and the image still becomes ready

#### Scenario: Unsupported daemon or obsolete settings
- **WHEN** the daemon platform is unsupported, or nonempty obsolete `M2T_SEARCH_IMAGE` or `M2T_SEARCH_PROFILE` is present
- **THEN** a search-requiring invocation diagnoses the platform or names the setting to unset, before build, pull or sandbox mutation, without selecting another distribution

### Requirement: Dedicated sandbox search
Search SHALL remain dedicated to the selected worktree, scope and GraphQL job, with no host port, attachment to the shared DB network or access from neighboring M2T sandbox networks. Unit and exec SHALL NOT provision or resolve search.

#### Scenario: Neighboring sandbox remains isolated
- **WHEN** integration and GraphQL sandboxes coexist
- **THEN** they have distinct search services and backing and cannot reach each other's search over M2T networks
- **AND** valid repeated Minimum runs reuse the selected compatible search without changing existing Magento setup and #60 GraphQL fixture hygiene

### Requirement: Legacy and incompatible sandboxes require explicit lifecycle action
Before modifying an existing selection, a search-requiring command SHALL refuse Full, incompatible or unproven backing and direct the operator to a fresh selection or the existing exact scoped lifecycle commands. Startup SHALL NOT remove the old sandbox, repurpose its DB or search data, or mutate neighbors.

#### Scenario: Actual Full sandbox encountered before service startup
- **WHEN** test or GraphQL selects a legacy Full sandbox, including one with a stopped container
- **THEN** the diagnostic identifies the selection and safe recreation choices, and the old container, mounts, DB and data remain unchanged
- **AND** existing scoped `down --dry-run`, confirmed `down` and explicit `reset` remain available independently of search startup prerequisites

#### Scenario: Operator retires proved disposable Full selections
- **WHEN** validated Minimum is available and the operator rolls it out
- **THEN** the operator uses the existing lifecycle per exact owned and quiescent Full selection, leaving active or unverifiable candidates pending
- **AND** only explicitly selected disposable state may be discarded, and any recreated sandbox starts fresh on Minimum

### Requirement: Validate supported Magento use and document the rollout
Delivery SHALL verify fresh integration install, GraphQL setup upgrade and reindex, and selected unchanged native Magento tests on fresh and reused Minimum selections. Operator guidance SHALL cover the heap override, verified platform and plugin limits, and scoped retirement and recreation.

#### Scenario: Representative workload
- **WHEN** Minimum runs the representative Magento search and reindex workload and selected integration/GraphQL tests
- **THEN** required tests pass without weakening assertions, search remains stable without OOM or restart, and repeat runs reuse the compatible sandbox with existing fixture hygiene
- **AND** delivery records the memory and stability observed for the Minimum workload
