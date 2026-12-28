# Proposal

## Why

Visitors to m2t.run need a direct link to the release notes for the stable version the official scripts select by default. A release can become Latest without a push to `main`, and a public tag alone does not establish approval.

## What Changes

- Add the [#96](https://github.com/rocker-code/m2t/issues/96) version link beside the logo in all 16 languages, preserving the responsive header and language controls from #115.
- Resolve the public release once per Pages build. Omit the link when selection fails and retry automatically on hourly builds from `main`. Keep local generation and tests offline.
- Reuse distribution metadata validation without downloading the package or claiming public installation has been proven.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `project-landing-page`: Specify the optional localized release link and extend push-only publication to scheduled refreshes on `main`.

## Impact

The change affects `scripts/site/`, `site/`, `.github/workflows/pages.yml`, README preview instructions and focused site and installer tests. Sharing the selection step in `scripts/distribution.py` requires regenerating both shell scripts. Their behavior, `global-distribution`, release authorization and publication stay unchanged. No new dependencies, services or browser API requests.
