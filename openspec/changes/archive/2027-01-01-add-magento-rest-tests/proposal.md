# Proposal

## Why

Developers and agents need to reproduce a Magento REST assertion locally and see the same test verified in CI. [Issue #125](https://github.com/rocker-code/m2t/issues/125) can now use the delivered functional store, runtime profiles and compatibility report to provide that workflow on three Magento lines.

## What Changes

- Add `m2t rest` for one native test file with an optional literal method, a narrowly scoped sandbox permission and optional JUnit export. Document prerequisites, examples and recovery in help, agent guidance and English usage guides.
- Run the selected project's REST configuration and bootstrap against a disposable private store. Verify the active adapter, preserve native failures and distinguish invalid selection, setup, execution, assertion and cleanup outcomes.
- Prove a real REST response on all three pinned patches. The native test creates a customer group and verifies both HTTP 400 and the JSON message when it submits a duplicate. A controlled change to the expected field must fail.
- Add three independently retryable REST checks to the twelve existing checks. Require all fifteen for compatibility and show REST through the shared README and localized site report after live proof.

## Capabilities

### New Capabilities

- `magento-rest-execution`: Select, run and verify native REST tests with isolated data, limited permissions, private evidence and owned cleanup.

### Modified Capabilities

- `magento-matrix`: Extend candidate verification, the required aggregate and evidence-backed reporting to REST while preserving Unit, Integration, GraphQL and Static.

## Impact

The host CLI, packaged skill, runner, functional preparation, private logs and reports, compatibility jobs and 16 site catalogs share this change. Preserve v1 project configuration, installed package compatibility, other suite behavior and release controls. Other adapters, edition-specific paths and general HTTP requests are outside scope.

Apply P02/P06/P09/P10 to ownership, checkout integrity, recovery and privacy; P03/P07 to runtime and test evidence; P04/P05/P11/P12 to the focused command and bounded guidance. Measure preparation, execution, cleanup and added CI cost under P01/P08.
