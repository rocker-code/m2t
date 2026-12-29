# Proposal

## Why

Contributors need security feedback before merge. The existing `runner-image` tests already build both local images, but give reviewers no combined view of checkout and image findings. [Issue #99](https://github.com/rocker-code/m2t/issues/99) defines different responses for project defects and third-party risk.

## What Changes

- Run digest-pinned Trivy in `test` for PRs including forks and pushes to main. Collect all three results and report failures safely.
- Block exposed secrets, M2T vulnerabilities, insecure project infrastructure and compatible high-priority dependency fixes. Document manual compatibility review, risk escalation and the required check.
- Assess current findings and remediate blockers within supported constraints. Preserve existing tests and release isolation.
- Qualify a dedicated OpenSearch Minimum 3.10.0 security recipe revision with corrected Ubuntu packages and a checksum-verified upstream Guava JRE replacement in `transport-grpc`. Require independent comparison with the prior recipe.

## Capabilities

### New Capabilities

- `contribution-security`: Security validation, triage and safe feedback for contributions and main.

### Modified Capabilities

- `global-distribution`: Add qualification requirements for this combined OS and library correction. Preserve the existing OS-only rule and release workflow.

## Impact

Changes validation in `.github/workflows/runner-image.yml`, adds a CI helper and installer-suite coverage, and updates contributor guidance, Dockerfiles, the SSH fixture, Minimum recipe, smoke checks and distribution documentation. Adds scanner and database downloads and scan time. No consumer installation procedure changes, publication changes, repository settings or external reporting.
