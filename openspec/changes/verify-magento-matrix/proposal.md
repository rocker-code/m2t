# Proposal

## Why

Maintainers need to know which native Magento cases actually ran on the M2T revision under review. Image smoke checks and the installed release consumer cannot establish nine independent candidate results (#122).

## What Changes

- Run Unit, Integration and GraphQL separately on each of three pinned public stores on GitHub-hosted Linux. Support local reproduction and individual retries.
- Reuse verified candidate images, enforce a stable required check before publication and preserve the independent protected release chain.
- Supply versioned, bounded results and retrieval rules to #123. Leave rendering, #94, additional suites and release execution outside this change.

## Capabilities

### New Capabilities

- `magento-matrix`: Hosted candidate execution, evidence reconciliation, promotion eligibility and safe reporting.

### Modified Capabilities

None. Existing runtime, initialization and distribution guarantees remain in force.

## Impact

`runner-image.yml`, image validation, live test helpers, workflow policy tests and operator documentation gain a common proof contract. P01/P08 bound runner cost; P02/P06/P10 protect checkouts, state and credentials; P03/P07/P09 govern proof and retries; P04/P05/P11/P12 keep reproduction and reporting focused on representative Magento tests.
