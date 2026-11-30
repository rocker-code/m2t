# Proposal

## Why

The Full OpenSearch default uses disproportionate memory in local Magento test sandboxes. [#61](https://github.com/rocker-code/m2t/issues/61) approves rolling out the measured Minimum configuration after [#60](https://github.com/rocker-code/m2t/issues/60) corrected native GraphQL fixture preparation.

## What Changes

- Package official OpenSearch Minimum 3.10.0 for Linux amd64 as a non-root M2T search image, validated on PRs and published to GHCR through the existing version-tag release workflow, with official consumer installation proof before runner alias promotion.
- Select Minimum with a 128 MiB equal heap and two CPUs for new supported integration and GraphQL environments; provide Full fallback and retain explicit image and heap overrides.
- Keep search dedicated to each existing sandbox identity. Adopt compatible installed search where safe; switch or roll back only owned disposable search storage, rebuilding from verified preserved Magento database state.
- Document effective settings, scope-specific switching/recovery, architecture and extension limits. Shared search, cleanup redesign and another tuning matrix are out of scope.

## Capabilities

### New Capabilities

- `sandbox-search-runtime`: packaged search distribution, effective configuration, dedicated ownership and DB-preserving transitions for Magento test sandboxes.

### Modified Capabilities

None. The new capability composes with existing persistent-environment, readiness, grouped execution and GraphQL fixture/hygiene contracts.

## Impact

Both Compose paths, environment/phase ownership and batch receipts, runner search preparation, distribution/CI and existing operator documentation/skill. [PR #62](https://github.com/rocker-code/m2t/pull/62) delivered #60 at `b2585db20f0f7a6387d0afc812bd6672f9c76f2f`; [#58](https://github.com/rocker-code/m2t/issues/58) and [#59](https://github.com/rocker-code/m2t/issues/59) supply evidence. Open [#56](https://github.com/rocker-code/m2t/issues/56) and [#57](https://github.com/rocker-code/m2t/issues/57) require sequencing review but do not block delivery of dedicated search.
