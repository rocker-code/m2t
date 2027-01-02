# Proposal

## Why

Developers and agents need to verify Magento SOAP changes with the same command locally and in CI. The fifteen checks at `4b3f67c` leave WSDL generation, SOAP authorization and native operations untested ([#126](https://github.com/rocker-code/m2t/issues/126)).

## What Changes

- Add `m2t soap` for one native API test file or literal method, with a restricted sandbox integration, private diagnostics and optional sanitized JUnit.
- Reuse disposable API preparation, ownership checks, reporting and teardown. Verify the effective SOAP adapter, local WSDL, actual operation and response. Distinguish WSDL and transport problems from assertion failures.
- Prove the same native customer group operation on all three pinned stores before enabling three independent checks. Require eighteen results and show SOAP in the shared README and localized site reports.
- Document the prerequisites, example, failure recovery and evidence in CLI help, agent guidance and English usage guides.

## Capabilities

### New Capabilities

- `magento-soap-execution`: Select and verify native SOAP tests in a disposable store.

### Modified Capabilities

- `magento-matrix`: Require three SOAP checks and report each verified result independently.
- `execution-log-reader`: Include SOAP in private log selection alongside existing producers.

## Impact

The packaged CLI, functional runner, test harness, candidate workflow and reporting consumers change. Keep v1 initialization, REST permissions and evidence, GraphQL reuse, public result fields and installed release verification compatible. No fixture edits, new service, edition switch or release.

Measure incremental time and resources (P01/P08). Protect concurrent jobs, project data and credentials (P02/P06/P10); bind results and recovery to observed execution (P03/P07/P09). Keep the command focused, discoverable and concise (P04/P05/P11/P12).
