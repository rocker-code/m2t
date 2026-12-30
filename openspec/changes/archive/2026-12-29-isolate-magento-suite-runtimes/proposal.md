# Proposal

## Why

Init can prepare compatible images while suite execution still uses independent defaults and persistent state from another checkout revision. Issue #121 needs proof that the selected Magento application actually runs under its reviewed profile.

## What Changes

- Resolve and verify the current application, dependencies, package and required services on every `unit`, `test` and `graphql` invocation. Reject incompatible inputs before reuse.
- Keep writable state independent through switches, concurrent runs and scoped recovery. Preserve verified immutable reuse.
- Adapt native PHPUnit execution and evidence to the three locked generations. Document observed compatibility and reproducible test selections for #122.

## Capabilities

### New Capabilities

### Modified Capabilities

- `magento-compatibility`: extend offline selection with suite execution, runtime verification, isolation and result requirements.

## Impact

CLI and runner scripts, Compose inputs, dependency and sandbox lifecycle, tests and English documentation. Preserve init v1, installed package verification, standalone tools, E2E and release proof. Exclude new suites, workflow or public reporting changes, fixture publication and releases.
