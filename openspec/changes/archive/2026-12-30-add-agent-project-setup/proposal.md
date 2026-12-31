# Proposal

## Why

[Issue #255](https://github.com/rocker-code/m2t/issues/255) asks for a single sentence that takes a developer from installation to a configured Magento project or a precise next action. A CLI can find `src/` and still reject its Magento version; an agent should explain that distinction and preserve the developer's choices.

## What Changes

- Ship a dedicated `m2t-setup` skill alongside `m2t-integration-tests` in the verified package. Keep one public CLI and the existing execution workflow.
- Guide the agent through target, authorization and PHPUnit choices, `m2t init --json`, read-only diagnostics and a concise, private report in the user's language. Keep testing separate.
- Make both skills follow the active installation on fresh install, update and repeat. Preserve verified historical pins, rollback and recovery, including the original single-skill `0.4.3` catalog.
- Place this copyable sentence immediately after the installation instructions and before manual configuration on all 16 localized pages, once the approved stable release is at least `0.4.4`:

  > Use the m2t-setup skill to configure m2t for this project.

- Document the same path, prerequisites, missing skill recovery, custom inputs and safe retries in the reviewed guides. Keep manual setup available across releases.

## Capabilities

### New Capabilities

None. Existing agent, distribution and site contracts cover this journey.

### Modified Capabilities

- `agent-test-guidance`: Separate setup from routine execution, require permission and evidence for setup, and distinguish installed files from fresh-session discovery.
- `global-distribution`: Verify release-specific skill inventories and activate the CLI and corresponding agent registrations together.
- `project-landing-page`: Gate the canonical prompt on the existing approved stable selection and localize the surrounding accessible controls.

## Impact

The change affects `skills/`, the package producer, verifier, generated entry points, installer and public smoke, site renderer and catalogs, README, installation guide, Wiki sources and focused tests. It consumes the existing initialization, diagnostics and [#254](https://github.com/rocker-code/m2t/issues/254) compatibility contracts unchanged. Release publication and public verification follow delivery separately.

P03–P05 and P11 guide discovery and bounded evidence. P02, P06, P07, P09 and P10 protect worktrees, verified versions, consent, recovery and privacy. P01, P08 and P12 favor one small instruction file, existing checks and no extra service, download channel or runtime.
