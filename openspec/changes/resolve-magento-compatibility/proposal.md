# Proposal

## Why

M2T #138 needs one answer to which runner and services match a selected Magento application. The current fixed runtime cannot express patch-specific differences across the three milestone 7 fixtures.

## What Changes

- Resolve exact source and product versions locally and reject contradictory or insufficient evidence before provisioning.
- Ship one validated, versioned matrix covering 2.4.7-p10, 2.4.8-p5 and 2.4.9. Separate profile targets, observed restore results and release identities.
- Provide an internal selection contract for CLI, packaging and CI with offline parity tests.

## Capabilities

### New Capabilities
- `magento-compatibility`: Determine one reviewed runtime profile from local Magento metadata.

### Modified Capabilities

None.

## Impact

Touches host skill resources, package assembly and inventory, tests and developer documentation. Existing discovery, init writes, installer behavior, Docker lifecycle and the current 2.4.9 path stay unchanged. Image publication, runtime adoption and public pass claims belong to later issues.
