# Proposal

## Why

Developers and agents need to verify what a shopper can actually click and read after a Magento change. [Issue #127](https://github.com/rocker-code/m2t/issues/127) adds that proof to the same candidate CLI and three-store checks used for other native suites.

## What Changes

- Add `m2t [--worktree <root>] functional <target> [--junit <new-host-file>]`. Select one self-contained guest storefront XML test or the supplied `M2tStorefrontProductTest`. Generate and execute it with the project's locked MFTF and Codeception.
- Prepare a disposable store and an isolated, on-demand headless browser. Verify the selected interaction, visible assertion, native report and disposal. Offer focused help, bounded English diagnostics, private receipts and optional sanitized JUnit.
- Add three independent Functional jobs and require all 21 results. Extend the README summary and 16 localized reports after proving the journey on all three fixture pins.

## Capabilities

### New Capabilities
- `magento-functional-execution`: Select, generate, run and verify one native MFTF test in an isolated browser; dispose of the store and browser safely.

### Modified Capabilities
- `magento-matrix`: Require the three Functional results and validate their specific runtime and evidence across CI and public reporting.
- `execution-log-reader`: Include private Functional execution logs in ID and worktree selection.

## Impact

The CLI, distributed skill, runner, functional lifecycle, evidence readers, compatibility checks, site translations and usage guides change together. Reuse the current project configuration, official image variants and package inventory. Keep external E2E adapters, other suites and release authorization unchanged. Mobile, Admin automation and a dedicated Sample Data suite are outside this change.

Apply P01/P08 to cold downloads, startup and resource limits; P02/P06/P09/P10 to isolation, privacy and recovery; P03/P07 to native proof and pins; P04/P05 to noninteractive feedback; and P11/P12 to a single reproducible shopper flow.
