# Proposal

## Why

[Issue #94](https://github.com/rocker-code/m2t/issues/94) asks Magento maintainers to be able to run an existing test on a clean GitHub Actions runner without interactive setup. The repository's own image pipeline cannot demonstrate that consumer experience.

## What Changes

- Provide one copyable workflow for trusted pushes. Check Linux amd64, Docker, Compose v2 and Python 3, install a pinned public release and supply private Composer credentials even with a warm vendor cache.
- Run an existing unit selection synchronously without a GraphQL dump. Report a positive executed count on success, preserve failures through cleanup and demonstrate exit 64 for empty and skipped-only selections.
- Deliver the English Wiki guide, Wiki index and README links and a static resource block in all 16 site languages together. Use one YAML source and distinguish tested suites from documented alternatives.
- Keep support conditional on real clean-runner evidence for anonymous installation, image pulls, successful tests and failures. Retain local checks while distribution is unavailable.

## Capabilities

### New Capabilities
- `consumer-ci`: Reliable noninteractive testing and evidence for consumer repositories.

### Modified Capabilities
- `project-landing-page`: Accessible localized discovery of the CI guide and workflow.

## Impact

Touches `examples/github-actions/m2t.yml`, README, `docs/wiki/`, `scripts/site/`, generated `site/` and tests. Reuses #77/#93 distribution, existing CLI semantics and #115 localization. No publishing changes, custom Action, additional provider or new CLI command. Limit any runtime fix to a reproduced CI blocker.
