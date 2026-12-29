# contribution-security Specification

## Purpose

Give maintainers actionable security feedback on contributions and main without exposing sensitive findings or changing release authorization.

## Requirements

### Requirement: Contribution-only scanning
The `runner-image` workflow SHALL run digest-pinned Trivy in `test` for every pull request including forks and push to `main` only. It SHALL retain existing checks, read-only permissions and disabled credential persistence, without repository secrets, registry writes, rebuilds or external reporting services.

#### Scenario: PR or main push
- **WHEN** validation reaches scanning
- **THEN** it scans the checkout for supported dependency vulnerabilities, secrets, infrastructure misconfigurations including Dockerfiles, and licenses
- **AND** scans the existing local `m2t-runner:dev` and `m2t-opensearch:ci` for vulnerabilities, secrets and licenses

#### Scenario: Tag or manual run
- **WHEN** a tag is pushed or validation is manually dispatched, even on main
- **THEN** no scanner setup, scan or scan result is required and release jobs and prerequisites remain unchanged

### Requirement: Complete and reliable outcomes
Validation SHALL collect an outcome for each target before deciding. Missing targets, scanner failures and missing or invalid reports SHALL fail the check independently of security findings.

#### Scenario: One target fails
- **WHEN** a local image is absent, a scan fails or its report is missing, malformed or for the wrong target
- **THEN** the summary names the affected target and operational error, preserves both other outcomes and reports failure without pulling a replacement image

### Requirement: Ownership and compatibility
Validation SHALL apply the same rules to new and existing findings by component ownership across all targets. It SHALL retain every severity, including LOW, UNKNOWN, unrated and unfixed findings. Reviewers SHALL assess fixes against supported Magento and M2T constraints and project tests and escalate unacceptable risks before merge.

#### Scenario: Independent security blockers
- **WHEN** any secret is detected, an M2T-owned component has a detected vulnerability or project infrastructure has a failed security check
- **THEN** each independently blocks regardless of severity or fix availability and requires correction or explicit security review before merge without automated waiver

#### Scenario: Third-party package in a lockfile or image
- **WHEN** a HIGH or CRITICAL dependency vulnerability has a compatible fix
- **THEN** it blocks until remedied wherever found
- **AND** uncertain fix compatibility is explicitly flagged for review and cannot silently qualify as incompatible

#### Scenario: Other dependency risk
- **WHEN** a dependency has lower or unknown severity or no compatible fix
- **THEN** validation warns without blocking on that finding and requests review of exposure, mitigation and replacement

### Requirement: Safe feedback
The check SHALL provide a short English Actions summary by target and category distinguishing blockers, warnings, informational licenses and operational errors with safe identifiers and remediation details where available. Logs, summaries and artifacts SHALL never contain matched secrets, source excerpts or raw secret reports. Contributor guidance SHALL document the policy, review process, coverage limitations and `test` check for branch protection.

#### Scenario: Successful validation
- **WHEN** scans are clean, license-only or warning-only
- **THEN** the security check passes and distinguishes each outcome including license information

#### Scenario: Sensitive output
- **WHEN** a synthetic secret occurs in a finding or scanner diagnostics
- **THEN** reviewers see the target and safe rule or error classification without the payload or surrounding code
