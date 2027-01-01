# Proposal

## Why

Developers and agents need the same command locally and in CI to check a PHP file with Magento's native static tests [#124](https://github.com/rocker-code/m2t/issues/124). Magento's strict-types assertion can succeed when its input list is empty, so M2T must verify which file the rule receives.

## What Changes

- Add `m2t static [--testsuite <name>] [--junit <new-host-file>] <Magento-relative-file.php>` for `Magento\Test\Php\LiveCodeTest::testStrictTypes`. Default to `PHP Coding Standard Verification`, honor an explicit compatible project suite and identify the single rule in help and results.
- Validate the selected project configuration, dependencies, input list, native result and completion. Keep tool output private, support fresh JUnit export and explain setup, execution and assertion failures separately.
- Document prerequisites, the controlled failure and recovery for humans and agents. Require three independent Static jobs alongside the nine existing jobs. Extend the README and localized site through the verified matrix source after proving each new selection.
- Whole-suite execution and other rules require separate tool and file-selection proofs. Auto-fixes, implementing linters, repository lint jobs and edition-specific behavior are outside this delivery.

## Capabilities

### New Capabilities

- `magento-static-execution`: Select, isolate, execute and verify a native static rule on current project source.

### Modified Capabilities

- `magento-matrix`: Add Static on each pinned line and require all twelve checks before promotion, preserving the shared v1 reporting contract.

## Impact

The CLI, runner and agent guidance gain a service-free selection using existing v1 projects and locked development tools. The candidate workflow, verification gate, translations and generated reports grow together under the existing `project-landing-page` requirements. No new service, project setting or runtime override is needed.

Apply P01/P08 to runner reuse and job cost, P02/P06/P09 to scratch isolation and recovery, P03/P07 to input and assertion proof, P04/P05/P10 to bounded feedback and private evidence, and P11/P12 to the narrow first workflow.
