# Proposal

## Why

Developers choosing a Magento runtime need to see which patches and native tests actually ran on `main`. [Issue #123](https://github.com/rocker-code/m2t/issues/123) can now use the verified per-job evidence delivered by #122 while keeping profile coverage and stable release availability separate.

## What Changes

- Publish one dated snapshot through the existing Pages build. Show a concise English README summary and an accessible table in all 16 site languages, with the tested revision, source run, observed versions and explicit gaps.
- Report Unit, Integration and GraphQL across Magento 2.4.7, 2.4.8 and 2.4.9. Follow reviewed suite enablement through seven rows. Preserve independent outcomes through retries, failures and refreshes.
- Explain global installation, explicit updates, automatic runtime selection, isolation, cache indicators and safe recovery in the README and reviewed Wiki sources.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `project-landing-page`: add trusted compatibility reporting shared with the README and linked runtime guidance.

## Impact

Extend `.github/workflows/pages.yml`, `scripts/site/`, the generated site, `site/style.css`, README, Wiki sources and associated tests. Reuse the `magento-matrix` reader and `magento-compatibility` policy. Preserve the gate, result schema, CLI, release selection, installation warnings, prompts, navigation and consent controls.

P03/P07/P10 govern evidence, identity and public fields; P02/P06/P09 protect isolation, permissions and recovery. P01/P05/P08 favor one bounded read and compact output. P04/P11/P12 keep setup and diagnosis actionable within existing channels. No new service, repository writes during publication, protection changes, new suites, release or separate Wiki deployment.
