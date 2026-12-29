# Proposal

## Why

[Issue #132](https://github.com/rocker-code/m2t/issues/132) revises #130: once setup is complete, an admin pushing a protected version tag should be the only manual step. The current workflow waits for approval and depends on private qualification infrastructure even when the exact artifacts are ready.

## What Changes

- **BREAKING** for operators: migrate explicitly to authorization by upstream tag creation. Preserve admin-only creation across all upstream refs and read-only fork PR, branch and manual validation.
- Retire release-time vulnerability and license analysis, baseline signing, component decisions, source inventory and approval infrastructure. Keep applicable licenses, attribution, private data isolation and maintainer guidance on redistribution obligations.
- Verify and publish the exact runner and Minimum images, prove installed Magento search, complete the two-asset Release, advance eligible stable channels and verify anonymous access. Resume interrupted delivery without replacing published bytes.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `global-distribution`: change release authorization, evidence, recovery and operator setup while preserving the public installer contract.

## Impact

Changes affect the runner and rehearsal workflows, release scripts, installer fixtures and operator documentation. PR/main scanning, search tuning and client formats remain unchanged. Development and verification simulate publication; this change authorizes no activation, settings edits, live releases, existing tag changes, `v0.3.0` retry or deletion of credentials or published material.
