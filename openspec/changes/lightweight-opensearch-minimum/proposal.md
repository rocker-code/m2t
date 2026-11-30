# Proposal

## Why

Full OpenSearch uses disproportionate memory in disposable Magento agent test sandboxes. [#61](https://github.com/rocker-code/m2t/issues/61), updated 2026-11-30T17:26:45Z, selects Minimum for all supported agent sandboxes and explicitly replaces the earlier in-place profile-change design with scoped recreation.

## What Changes

- Package official OpenSearch Minimum 3.10.0 for Linux amd64 as a verified non-root M2T image and deliver it through the authorized version-tag release workflow.
- Use Minimum with 128 MiB equal heap and two CPUs for integration and GraphQL, retaining the heap override. Diagnose unsupported Docker servers and obsolete image settings explicitly.
- Refuse existing Full or unverifiable selections before mutation. Use a new sandbox or explicitly remove and recreate the owned disposable selection through the existing lifecycle.
- After verified Minimum availability, retire all old M2T Full agent selections through existing scoped lifecycle commands as ownership and quiescence are established. Report and retain blocked candidates without touching unrelated resources.

## Capabilities

### New Capabilities

- `sandbox-search-runtime`: packaged Minimum, effective resources, dedicated isolation and safe operator-driven retirement of legacy search sandboxes.

### Modified Capabilities

None. Preserve the existing readiness, lifecycle and GraphQL fixture contracts.

## Impact

Both Compose test paths, scoped startup guards, installer/CI release metadata and existing docs/skill. [#58](https://github.com/rocker-code/m2t/issues/58) and [#59](https://github.com/rocker-code/m2t/issues/59) are research evidence; [#60](https://github.com/rocker-code/m2t/issues/60) is delivered by [PR #62](https://github.com/rocker-code/m2t/pull/62) at `b2585db20f0f7a6387d0afc812bd6672f9c76f2f`. Keep dedicated isolation and recheck open [#56](https://github.com/rocker-code/m2t/issues/56) and [#57](https://github.com/rocker-code/m2t/issues/57) before merge.
