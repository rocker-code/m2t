## Why

The reviewed #138 policy selects three PHP minors, while releases identify a single runner and search pair. Issue #139 needs a verified mapping for every selected image before installers can use that policy.

## What Changes

- Build and smoke each distinct Linux amd64 runner and shared Minimum once per build context. Pin upstream services without rebuilding them.
- Carry the complete catalog through protected publication, retries, installed consumer proof and anonymous verification.
- Package the catalog alongside the policy while retaining the two public assets, current pair, aliases and 2.4.9 proof.

## Capabilities

### New Capabilities

### Modified Capabilities

- `global-distribution`: require a complete verified image catalog for new releases.

## Impact

Runner build, smoke scripts, release workflow and evidence, package inventory, bootstrap generation, installer regression tests and operator guide. Project selection, download timing, support decisions and #122 source qualification stay outside this change.
