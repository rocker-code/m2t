# Sandbox Search Runtime Delta

## Purpose

Select and run dedicated search for Magento test sandboxes, and preserve owned Magento database state when the search distribution or configuration changes.

## ADDED Requirements

### Requirement: Verified maintained Minimum image
M2T SHALL deliver a non-root Linux amd64 image of verified official OpenSearch Minimum with its bundled JDK and writable data and logs. Official releases SHALL publish tested versioned images with immutable digest and provenance, and the installed package SHALL consume the matching immutable image reference.

#### Scenario: Release image on supported Docker
- **WHEN** an authorized version-tag release publishes a new Minimum image
- **THEN** its manifest, upstream version and archive checksum, pinned base, image digest, provenance and license/security check results are traceable
- **AND** a clean read-only consumer installs the exact runner/package revision through the official installer, runs the installed CLI and proves the running search container used the paired published digest, reached readiness and ran a search test
- **AND** moving runner aliases advance to the verified runner digest only after that proof; failure leaves prior aliases in place
- **AND** pull requests, main pushes and manual validation do not publish it

### Requirement: Effective search selection
M2T SHALL apply the same search selection in integration and GraphQL: a nonempty `M2T_SEARCH_IMAGE` overrides profile selection; otherwise `M2T_SEARCH_PROFILE` selects `auto` or `full`. Nonempty `M2T_SEARCH_HEAP` overrides the chosen heap equally for initial and maximum heap. Empty values act as unset. Invalid effective configuration SHALL produce an actionable diagnostic.

#### Scenario: New sandbox on Linux amd64
- **WHEN** integration or GraphQL prepares a new supported Docker sandbox with no overrides or with `auto`
- **THEN** it selects Minimum, Xms=Xmx=128m, a two-CPU Docker quota, JVM ActiveProcessorCount=2 and node.processors=2
- **AND** it uses normal JIT and bundled G1GC, leaving default memory limits, swap policy, caching, analyzers and Magento-managed index settings untouched

#### Scenario: Select the Full fallback
- **WHEN** the operator selects `full` on Linux amd64 without an explicit image
- **THEN** the managed Full distribution uses Xms=Xmx=256m and a two-CPU quota by default, with the stock Full startup contract
- **AND** a provided heap override replaces both heap values

#### Scenario: Explicit existing custom image
- **WHEN** the operator sets `M2T_SEARCH_IMAGE`, even together with a profile selector
- **THEN** M2T uses that image and its existing Compose contract with 512m default or the explicit heap
- **AND** no managed-image CPU quota, Minimum-only options or custom entrypoint substitution is applied

#### Scenario: Unverified Docker architecture or unavailable managed image
- **WHEN** the Docker server platform is outside verified Minimum support or the selected managed image is unavailable
- **THEN** unsupported platforms use the existing compatible Full configuration or fail with a clear diagnostic before pulling Minimum
- **AND** a failed Minimum build, pull or boot on supported hardware names the problem and directs the operator to Full or an explicit image rather than silently switching

### Requirement: Dedicated search access
M2T SHALL keep search on the selected sandbox's private Compose network without host ports, shared database-network attachment or cross-sandbox access. Unit and exec SHALL neither provision nor prepare search.

#### Scenario: Worktrees, scopes and GraphQL jobs coexist
- **WHEN** separate integration worktrees, GraphQL scopes or GraphQL jobs run on the same Docker host
- **THEN** search containers, endpoints and mutable data are scoped to the selected environment and cannot be reached from another sandbox via M2T's networks
- **AND** conflicting ownership, foreign mounts or attachments are rejected before adoption or mutation

### Requirement: Compatible search reuse and legacy adoption
M2T SHALL use effective configuration, immutable image identity, ownership and backing state to determine whether search can be reused. Existing unmarked dedicated search SHALL be adopted only when its compatible legacy configuration and runtime identity can be proven, without discarding its data solely because M2T was updated.

#### Scenario: Repeat and safe legacy adoption
- **WHEN** the requested search is compatible, or a verified legacy sandbox has no profile or image override requesting a change
- **THEN** M2T retains the compatible runtime and storage and reports legacy effective settings where applicable; on first legacy adoption the literal configured Compose image reference, container ID and exact mounts remain unchanged through service startup
- **AND** it does not reindex or reinstall solely because of adoption or a warm repeat

### Requirement: DB-preserving search transition
When effective search identity changes, M2T SHALL verify ownership and quiescence under the existing selection locks, rebuild only owned disposable search storage, and materialize the new search state from the existing scoped Magento database before admitting tests. Search switching SHALL NOT reset, import, recreate or revert Magento databases.

#### Scenario: Switch or roll back an owned idle sandbox
- **WHEN** an operator changes the effective profile or image on an owned compatible installation, or explicitly selects a previously compatible fallback
- **THEN** the selected sandbox gets fresh compatible search backing, reindexes from its preserved DB and retains unrelated state and all neighboring sandboxes
- **AND** GraphQL attests the complete clean SQL before changing search; before publishing readiness it proves durable DB contents and schema are unchanged except for narrowly allowed derived fulltext indexer and scoped query-processing state, and verifies realtime policy and newly materialized indexes without a search-triggered SQL restore
- **AND** same-sandbox profile rollback uses the current CLI; an older CLI without equivalent ownership and compatibility proof requires a new isolated selection

#### Scenario: Uncertain or interrupted transition
- **WHEN** activity or identity is uncertain, GraphQL clean SQL cannot be proven, or replacement, readiness or reindex fails partway
- **THEN** M2T preserves the database, neighbor resources and all storage of uncertain ownership, reports the selected scope and actionable next step, and publishes no false ready state
- **AND** after interruption during native reindex with SQL writes, a later invocation must prove quiescence and compare the current DB with the same durable pre-reindex proof, accepting only permitted partial derived writes; only then may it resume or roll back without reusing incompatible search data
- **AND** unexpected SQL changes or unverifiable evidence prevent retry and readiness publication and cannot be hidden by dumping a new baseline or restoring SQL

#### Scenario: Reset or down after switching
- **WHEN** the existing reset or down command targets a known selection that uses managed search
- **THEN** its existing preview, activity and ownership rules apply to search backing and only resources authorized by that command are affected
- **AND** neighboring search, databases, shared infrastructure and other scopes remain outside the operation

### Requirement: Observable supported search behavior
M2T SHALL document profile selection, heap override, architecture and plugin limitations, scope-specific switching and rollback, and bounded readiness diagnostics. Delivery SHALL demonstrate a substantial memory reduction against the former default on a comparable representative workload and support fresh installation, upgrade, reindex and the selected unchanged native Magento tests.

#### Scenario: Prove the released defaults
- **WHEN** the prior Full default and the Minimum candidate run the same representative search and reindex workload in disposable scopes
- **THEN** evidence identifies effective versions and resources, explains metric and workload limits, reports substantial reduction, and records failures, OOM and restarts
- **AND** fresh integration installation, GraphQL dump preparation with setup upgrade and native fixture indexing, and focused native integration and GraphQL tests succeed without weakening assertions
