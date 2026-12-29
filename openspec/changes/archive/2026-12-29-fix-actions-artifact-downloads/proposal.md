# Proposal

## Why

The `v0.4.0` run stopped in `publish` before consumer verification. [Issue #134](https://github.com/rocker-code/m2t/issues/134) reproduced HTTP 415 for both Actions ZIPs because the release client requested the media type used for Release assets.

## What Changes

- Request Actions archives by original ID with a GitHub API media type and stream the redirected ZIP for verification.
- Preserve binary Release asset comparisons, metadata checks, credential isolation and safe retries.
- Exercise request construction and redirects offline, including a regression against the tagged client.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `global-distribution`: Specify how release jobs retrieve and verify Actions archives and existing Release assets.

## Impact

The shared reader in `scripts/release_artifacts.py` serves publication, consumer verification and completion. Tests belong in `tests/installer/image_publication_test.py`. Workflow permissions, event guards, uploads, public installers and dependencies stay unchanged. No live rerun, publication, tag changes or replacement of frozen builds. Merging cannot change the code executed by `v0.4.0`.
