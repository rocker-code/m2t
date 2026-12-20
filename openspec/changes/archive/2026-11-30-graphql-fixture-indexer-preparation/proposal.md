# Proposal

## Why

The consumer GraphQL adapter imports a preinstalled dump and bypasses the native API-functional install step that sets indexers to realtime and reindexes. With the dump's scheduled modes, unchanged native product-search fixtures can persist products that are still invisible to stock/search indexes when the test queries them (rocker-code/m2t#60).

## What Changes

- Prepare a scoped, versioned realtime mode policy for the supported fixture-dependent catalog, stock and search indexers in the preinstalled GraphQL sandbox.
- Materialize and verify indexes before readiness and validate the effective policy with the existing database/search integrity checks on reuse and restore. Reject or rebuild incompatible older baselines explicitly.
- Preserve modes for scheduled-only exporters and out-of-policy indexers, native fixture/assertion code, development and integration semantics, and the CLI contract. No per-test/request reindex workaround or OpenSearch image change.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `graphql-functional-sandbox`: A preinstalled baseline must provide fixture-compatible indexer modes and search state throughout preparation, reuse and recovery.

## Impact

GraphQL runner preparation, Magento index observation, phase/baseline validity and existing hygiene checks. Verification uses Magento 2.4.8-p4 in an isolated copy with the candidate runner; no consumer changes or package dependencies are needed. #56, #58 and #59 are context, not delivery prerequisites; #61 consumes #60.
