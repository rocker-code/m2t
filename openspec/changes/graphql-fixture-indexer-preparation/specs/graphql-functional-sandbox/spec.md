# Spec Delta

## ADDED Requirements

### Requirement: Fixture-compatible preinstalled GraphQL indexes
Preinstalled GraphQL sandboxes SHALL bind clean baseline validity to the current realtime mode policy for supported catalog, stock and search indexers. The sandbox SHALL verify applicable modes and materialized index state before readiness, on reuse and during recovery, while preserving modes outside that policy and keeping it local to the selected GraphQL sandbox.

#### Scenario: Native catalog fixtures on a scheduled-mode dump
- **WHEN** a fresh preinstalled GraphQL sandbox imports a dump with supported fixture indexers in scheduled mode
- **THEN** only applicable policy indexers are switched to realtime and indexes are materialized before the sandbox becomes ready
- **AND** unchanged native custom-attribute filtering and relevance search tests can find the fixture products without a per-test or per-request global reindex

#### Scenario: Clean reuse and fixture recovery
- **WHEN** the sandbox repeats a run against a compatible baseline or restores it after fixture or HTTP mutation
- **THEN** the sandbox proves the realtime policy and existing database/search integrity before re-entering readiness
- **AND** clean warm reuse does not perform a mode transition or full reindex

#### Scenario: Incompatible baseline or unverified index state
- **WHEN** an old baseline lacks the current policy, the live modes drift, or required mode or index verification fails
- **THEN** the sandbox safely rebuilds or restores the selected scope and verifies it, or stops with concise actionable recovery guidance
- **AND** an unverified state is never published or reused as ready

#### Scenario: Modes outside the GraphQL policy
- **WHEN** scheduled-only exporters or other out-of-policy indexers are present, or an integration or development scope is used alongside GraphQL
- **THEN** the GraphQL preparation and scoped recovery preserve indexer modes outside the selected policy and leave other scopes unchanged
