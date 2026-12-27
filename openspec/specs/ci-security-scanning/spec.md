# ci-security-scanning Specification

## Purpose

Give M2T maintainers a reliable CI decision for the checkout and both local images without disclosing sensitive scan data.

## Requirements

### Requirement: Read-only candidate scans
The `runner-image` workflow SHALL run digest-pinned Trivy in `test` on pull requests, including forks, and pushes to `main`. It SHALL scan the checkout for supported dependency vulnerabilities, secrets, infrastructure misconfigurations including Dockerfiles, and licenses, and both local images for vulnerabilities, secrets and licenses.

#### Scenario: Ordinary validation
- **WHEN** a pull request or `main` push runs
- **THEN** scans reuse `m2t-runner:dev` and `m2t-opensearch:ci` from the existing builds without additional builds, registry writes, repository secrets or external reporting
- **AND** all existing tests and their failure behavior remain in force

#### Scenario: Release and manual isolation
- **WHEN** a version tag is pushed or a workflow is dispatched manually
- **THEN** the new scans do not run and only authorized tag pushes retain the exact OCI scans, private evidence, composition review, publication, consumer proof and promotion sequence

### Requirement: Complete evidence and category policy
CI SHALL collect an outcome for each target before deciding. Scanning SHALL pass only with successful scans, valid reports and rules, and no unexcepted vulnerabilities, secrets or misconfigurations. License findings SHALL remain visible as warnings on every target without requiring exceptions. Existing and new findings SHALL receive identical treatment.

#### Scenario: One unresolved security finding
- **WHEN** any target has an unexcepted vulnerability, secret or misconfiguration
- **THEN** `test` fails even for LOW, UNKNOWN, unrated or unfixed findings and reports all targets

#### Scenario: Only license findings
- **WHEN** successful scans with valid reports and policy find only licenses
- **THEN** scanning passes with warnings and shows full per-target license counts
- **AND** any matching license exceptions appear separately with expiry dates without reducing those counts

#### Scenario: Valid empty results
- **WHEN** three successful scans return valid reports without findings and the exception set is empty
- **THEN** scanning passes even if the pinned scanner omits empty result or category lists

#### Scenario: Operational failure
- **WHEN** a target is missing, a scanner fails or a report is absent, invalid or belongs to another target
- **THEN** CI identifies the affected target, reports the other outcomes and fails regardless of exceptions

### Requirement: Scoped temporary exceptions
CI SHALL validate the entire version-controlled `.trivyignore.yaml` as its sole exception source before applying any entry. Each entry SHALL specify a category, exact ID, target, applicable path or package scope, a nonblank `statement` explaining the temporary risk acceptance and a real `expired_at` date in `YYYY-MM-DD` format. Blanket exclusions and alternate suppressions SHALL be prohibited.

#### Scenario: Exact scope
- **WHEN** a justified future-dated exception matches the sole blocking finding
- **THEN** scanning passes and reports the applied exception and its expiry
- **AND** adding a blocking finding outside its category, ID, target, path or package scope fails the check

#### Scenario: Invalid or expired rule
- **WHEN** any entry, including a license entry, is malformed, incomplete, overly broad, blank in justification or expired
- **THEN** validation fails and no exceptions apply, even if the invalid entry matches nothing
- **AND** a rule valid immediately before 00:00 UTC on its expiry date is expired at that instant without a repository edit

### Requirement: Safe actionable feedback
CI SHALL provide a short English Actions summary by target and category with safe identifiers and remediation details where available. Documentation SHALL explain blocking findings, license warnings, the branch protection check name and the exception process with a sanitized example.

#### Scenario: Mixed results or scanner errors
- **WHEN** reports, diagnostics or exception fields contain sensitive or untrusted text
- **THEN** the summary separates unresolved security findings, license warnings, applied exceptions with expiry dates and operational errors
- **AND** logs, summaries and artifacts never expose matched secrets, source excerpts or raw secret reports
