# Proposal

## Why

[Issue #94](https://github.com/rocker-code/m2t/issues/94) asks Magento maintainers to be able to run an existing test on a clean GitHub Actions runner without interactive setup. The repository's own image pipeline cannot demonstrate that consumer experience.

## What Changes

- Provide one copyable workflow for trusted pushes with exact official installation, private Composer setup, synchronous unit testing and scoped cleanup.
- Link the Wiki guide and example from project documentation and localized feature sections. Identify prerequisites and distinguish verified outcomes from pending variants.
- Require real clean-runner evidence before claiming support; keep local verification independent of release availability.

## Capabilities

### New Capabilities
- `consumer-ci`: Reliable noninteractive testing and evidence for consumer repositories.

### Modified Capabilities
- `project-landing-page`: Accessible localized discovery of the CI guide and workflow.

## Impact

Touches `examples/`, README, `docs/wiki/`, `scripts/site/`, generated `site/` and tests. Reuses #77/#93 distribution and #91 localization. No publishing changes, custom Action, new provider or CLI interface.
