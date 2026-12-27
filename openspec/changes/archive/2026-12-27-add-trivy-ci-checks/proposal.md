# Proposal

## Why

Today Trivy inspects release candidates only on version tags. [Issue #99](https://github.com/rocker-code/m2t/issues/99) calls for earlier feedback on the checkout and both local images. The owner's later decision supersedes the issue's 2026-12-27 18:41:44 UTC revision for licenses: they are warnings on every target.

## What Changes

- Run digest-pinned Trivy in `runner-image` on pull requests and pushes to `main`.
- Fail `test` for any unresolved vulnerability, secret or misconfiguration regardless of age, severity or fix availability. Fail closed on operational or validation errors.
- Show all license counts as warnings. No license exception is required to pass.
- Validate only scoped, justified, time-limited exceptions in `.trivyignore.yaml`. Introduce no risk acceptances or baseline.
- Summarize all three targets safely in English, separating applied exceptions and expiry dates. Document the policy, a sanitized example and the branch protection check name.

## Capabilities

### New Capabilities

- `ci-security-scanning`: Scan coverage, failure policy and safe reporting for M2T validation.

### Modified Capabilities

## Impact

Changes affect `.github/workflows/runner-image.yml`, a local policy helper under `scripts/`, exception configuration, `tests/installer/` and the runner workflow guide. Existing security findings can block CI immediately. Preserve all tests and tag-only release controls. Consumer projects, repository rules, external reporting and automatic tickets are out of scope.
