# Proposal

## Why

Review of [the first 0.3.0 candidate](https://github.com/rocker-code/m2t/actions/runs/52148155251) confirmed artifact integrity but left security and redistribution questions open. Preparing `0.3.0-rc.2` requires reducing avoidable runner dependencies and giving reviewers evidence tied to the actual bytes recipients would obtain.

## What Changes

- Ship PHP 8.4 and the existing Magento and developer tools without the extension installer, compiler toolchain or development headers in runner layers. Preserve the opt-in coverage workflow with a separate build step for custom images.
- Bind candidate SPDX and SLSA statements to each Linux amd64 runtime manifest during local preparation and revalidation. Preserve the encrypted review path and existing authorization boundaries.
- Preserve third-party notices and provide a repeatable review procedure for vulnerabilities, license findings and recipient access to corresponding sources and modifications. Unresolved obligations keep distribution on hold.
- Keep OpenSearch Minimum unchanged. Consider only an Ubuntu security fix with demonstrated benefit and comparative proof of unchanged behavior and performance. A changed recipe requires a new immutable revision.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `global-distribution`: Define runner contents, candidate attestation checks, conditions for accepting an OS-only search refresh and evidence for composition review.

## Impact

Producer image recipes, `scripts/release-images.py`, focused image and publication tests, the PCOV fixture and operator guidance. Downstream Dockerfiles that compile extensions directly in the stock image will need the documented separate builder. The supported PHP tool interface, search configuration, package format and consumer workflows stay unchanged.

This is a prerequisite for #94. It excludes #94 implementation and pins, #99 scanner work, new CI jobs, any remote writes, tags, approval, publication, visibility changes and public availability claims.
