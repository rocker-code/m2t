# Spec Delta

## Purpose

Enable Magento maintainers to run existing tests safely on a disposable GitHub Actions runner.

## ADDED Requirements

### Requirement: Standalone consumer workflow
The project SHALL provide one versioned YAML file for a trusted branch push with read-only checkout, exact official M2T installation and cross-step PATH. It SHALL run an existing unit selection relative to `magento_root` without a terminal, agent, host PHP or Composer, manual runner preparation or GraphQL dump.

#### Scenario: Clean consumer checkout
- **WHEN** a maintainer copies the example, supplies documented inputs and selects three passing tests on clean Linux amd64 with Docker and Compose v2
- **THEN** installation verifies the requested version and public images, and the job waits for the three-test success summary and exits zero

#### Scenario: Unavailable installation
- **WHEN** the exact release, installer confirmation or an image is unavailable
- **THEN** setup fails visibly before testing without falling back to another version

### Requirement: Private setup and reliable completion
The workflow SHALL restrict Composer JSON to private temporary `$HOME/.composer/auth.json` for trusted execution, with no disclosure to untrusted code, logs, artifacts or caches. It SHALL clean job-owned resources on success and failure, preserve unrelated state and report the original failure stage and nonzero status even if cleanup fails.

#### Scenario: Missing secret on a cold run
- **WHEN** the required secret is absent
- **THEN** preparation fails noninteractively with a short safe diagnostic, no PHPUnit run and no leftover credentials

#### Scenario: Assertion failure
- **WHEN** a selected assertion fails
- **THEN** the job reports the bounded failure summary and remains failed after cleanup

#### Scenario: Untrusted contribution
- **WHEN** an untrusted branch or fork proposes changes
- **THEN** the example does not run those changes with secrets

### Requirement: Reproducible guidance
The README and Wiki index SHALL lead to a guide covering one-time initialization, substitutions, prerequisites, resource sizing, missing inputs, suite-specific setup, cleanup and verified returns. Support claims SHALL require sanitized real hosted evidence for the copied workflow.

#### Scenario: Choosing a suite
- **WHEN** a reader adapts the unit example for integration or GraphQL
- **THEN** the guide identifies the corresponding CLI invocation, required inputs including synthetic SQL for GraphQL, and which variants have actually run

#### Scenario: Only local checks available
- **WHEN** public installation, image pulls or hosted success and failure remain unverified
- **THEN** documentation marks validation pending and distinguishes illustrative summaries from observations
