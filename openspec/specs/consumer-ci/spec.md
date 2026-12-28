# consumer-ci Specification

## Purpose

Enable Magento maintainers to run existing tests safely on a disposable GitHub Actions runner.

## Requirements

### Requirement: Standalone consumer workflow
The project SHALL provide one versioned YAML file for a trusted branch push with read-only checkout. The job SHALL check Linux amd64, usable Docker, Compose v2 and Python 3 before installing a fixed public M2T release with the official installer. It SHALL verify the installed version and make the CLI available across steps without manual runner preparation, prompts, an AI agent, host PHP or host Composer.

#### Scenario: Clean consumer checkout
- **WHEN** a maintainer copies the example into a Magento repository, supplies documented inputs and pushes to the trusted branch on a clean GitHub-hosted runner
- **THEN** the installer obtains the pinned release and verifies both public images anonymously, and a later step runs the installed CLI

#### Scenario: Unsupported runner
- **WHEN** the platform is incompatible, Docker is unreachable, Compose v2 is unavailable or Python 3 is missing
- **THEN** preflight fails with a concise prerequisite diagnostic before installation, credential setup or test execution

#### Scenario: Unavailable installation
- **WHEN** the exact release, installer confirmation or an image is unavailable
- **THEN** setup fails visibly before testing without falling back to another version
- **AND** a version mismatch also fails before credential setup

### Requirement: Private setup and reliable completion
The workflow SHALL supply a valid JSON object from an Actions secret in a temporary `$HOME/.composer/auth.json` readable only by the runner user, even on vendor cache hits. Credentials SHALL remain unavailable to untrusted code, logs, artifacts and caches.

#### Scenario: Missing secret on a cold run
- **WHEN** the required secret is absent, malformed or not a JSON object
- **THEN** preparation fails noninteractively with a short safe diagnostic, no PHPUnit run and no leftover credentials

#### Scenario: Missing file with cold and warm dependencies
- **WHEN** the installed unit CLI runs without the fixed credential file on an otherwise valid project, first with no vendor cache and again with a compatible warm cache
- **THEN** both attempts exit 70 during credential checks before vendor lookup or PHPUnit, without prompting, changing the cache or exposing secrets

#### Scenario: Untrusted contribution
- **WHEN** an untrusted branch or fork proposes changes
- **THEN** the example does not run those changes with secrets

### Requirement: Trustworthy test results and cleanup
The job SHALL wait for `m2t unit` on an existing path relative to `magento_root` without a GraphQL dump. Success SHALL require exit 0, a reported positive executed test count and successful cleanup. On every outcome the job SHALL remove temporary credentials and job-owned resources, preserve pre-existing files and unrelated resources, and retain the first failure stage and status with a concise diagnostic.

#### Scenario: Successful selection
- **WHEN** one or more tests execute successfully
- **THEN** the example reports the executed count and CLI exit 0 and passes after cleanup

#### Scenario: Assertion failure
- **WHEN** a selected assertion fails
- **THEN** the job reports the test failure and retains the original nonzero CLI status through cleanup

#### Scenario: No executable tests
- **WHEN** a filter matches no tests or the selection contains only skipped unit tests
- **THEN** each run reports CLI exit 64 and fails the job even if PHPUnit returned zero
- **AND** a missing or unreadable execution report cannot establish success

#### Scenario: Cleanup also fails
- **WHEN** cleanup fails after setup or test execution
- **THEN** the job reports the cleanup error, remains failed and preserves any earlier failure

### Requirement: Reproducible guidance
The README and Wiki index SHALL lead to an English guide under `docs/wiki/` covering the single YAML, all substitutions, prerequisites, runner sizing, missing inputs, suite setup, cleanup and observed exit codes. Support claims SHALL require sanitized real hosted evidence for the copied workflow.

#### Scenario: Prepare the project
- **WHEN** a maintainer follows the guide for the first time
- **THEN** they can run `m2t init --json` once, review and commit `.m2t/config.json` and `.m2t/templates/env.php.template`, supply the suite inputs and copy the example into `.github/workflows/`

#### Scenario: Choosing a suite
- **WHEN** a reader adapts the unit example for integration or GraphQL
- **THEN** the guide explains `m2t test app/code/Vendor/Module/Test/Integration` and `m2t graphql <path>`, their inputs and cleanup, and which variants have actually run
- **AND** only GraphQL requires a compatible synthetic SQL dump

#### Scenario: Report hosted outcomes
- **WHEN** the workflow is presented as validated
- **THEN** the PR records the clean runner, pinned release, anonymous install and image pull results, suites exercised, counts, observed exit codes and sanitized run evidence for success, assertion failure, setup failure and cleanup

#### Scenario: Only local checks available
- **WHEN** public installation, image pulls or hosted success and failure remain unverified
- **THEN** documentation marks validation pending and distinguishes illustrative summaries from observations
