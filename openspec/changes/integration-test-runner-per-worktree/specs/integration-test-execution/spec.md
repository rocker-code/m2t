# Spec Delta

## Purpose

Define how a Magento 2 integration test run executes inside a per-worktree instance and what the caller gets back, so that an agent's run behaves like the project's own integration test flow while the instance isolates it.

## ADDED Requirements

### Requirement: Supported Runtime
The runner SHALL provide PHP 8.4 CLI with the PHP extensions Magento 2.4.8+ integration tests require. Its integration services SHALL be MariaDB 11.4, OpenSearch 3 and RabbitMQ. Service images SHALL be overridable by configuration without rebuilding the runner.

#### Scenario: Rancho suite runs on the default runtime
- **WHEN** the Rancho Magento 2 integration suite runs in an instance with default configuration
- **THEN** it installs the sandbox and runs on PHP 8.4 against MariaDB 11.4, OpenSearch 3 and RabbitMQ

### Requirement: Platform Compatibility Is Checked Before Running
Before PHPUnit starts, the run SHALL verify that the vendor cache it uses satisfies the runner's PHP platform. On a mismatch it SHALL exit with a distinct CLI error code and a message naming the required and actual versions.

#### Scenario: Lock requires a newer PHP
- **WHEN** the worktree's lock requires a PHP version the runner does not provide
- **THEN** the run exits with the platform-mismatch CLI error code before any sandbox installation starts

### Requirement: Per-Instance Install Configuration
Each run SHALL use an install configuration generated for its instance. The configuration SHALL take every option from the worktree's `dev/tests/integration/etc/install-config-mysql.php.dist`, overriding only the database, search engine and message broker connection options with the instance's own services.

#### Scenario: Project install options are preserved
- **WHEN** the worktree's `install-config-mysql.php.dist` sets a non-connection option such as `consumers-wait-for-messages`
- **THEN** the generated configuration keeps that option's value

#### Scenario: Stale project configuration is ignored
- **WHEN** the worktree contains an `install-config-mysql.php` pointing at the development stack's hosts
- **THEN** the run connects only to its own instance's services

### Requirement: Integration Database Is Provisioned Per Run
Before PHPUnit starts, the run SHALL ensure the instance's integration database exists and the test user has full privileges on it, so that a fresh or reset instance needs no manual database step.

#### Scenario: Fresh instance
- **WHEN** a run starts on a newly created instance
- **THEN** the integration database and its user exist before sandbox installation begins

### Requirement: PHPUnit Invocation
`m2t test` SHALL run the worktree's PHPUnit from `src/vendor/bin/phpunit` in `src/dev/tests/integration`, with `phpunit-rancho.xml.dist` when present and `phpunit.xml.dist` otherwise, unless `--config <file>` names one. It SHALL keep the configuration's `TESTS_CLEANUP` value.

#### Scenario: Default configuration selection
- **WHEN** the worktree has `src/dev/tests/integration/phpunit-rancho.xml.dist` and no `--config` is given
- **THEN** PHPUnit runs with that configuration

#### Scenario: Explicit configuration
- **WHEN** the agent runs `m2t test --config phpunit.xml.dist app/code/Rancho/Club/Test/Integration`
- **THEN** PHPUnit runs with `phpunit.xml.dist`

### Requirement: Test Path And Option Arguments
Test path arguments SHALL be relative to the worktree's `src/` directory and MAY contain glob patterns, which the run expands in sorted order. Arguments starting with `-` SHALL pass to PHPUnit unchanged. A path matching nothing SHALL fail with a CLI error code before installation.

#### Scenario: Module test directory
- **WHEN** the agent runs `m2t test app/code/Rancho/Club/Test/Integration --filter FavoriteFlowTest`
- **THEN** PHPUnit runs the tests in that directory with `--filter FavoriteFlowTest`

#### Scenario: Glob pattern
- **WHEN** the agent runs `m2t test 'app/code/Rancho/*/Test/Integration'`
- **THEN** PHPUnit receives every matching directory in sorted order

#### Scenario: Path with no match
- **WHEN** the agent runs `m2t test app/code/Rancho/Missing/Test/Integration`
- **THEN** the run exits with the invalid-arguments CLI error code and no sandbox installation starts

### Requirement: Exit Status Reflects The Test Result
The CLI SHALL exit with PHPUnit's exit code when PHPUnit ran. When the run failed before or around PHPUnit (setup, services, vendor, lock, arguments), it SHALL exit with a CLI error code distinct from every PHPUnit exit code, one per failure category, as documented by `m2t --help`.

#### Scenario: Failing test
- **WHEN** a test assertion fails
- **THEN** the CLI exits with PHPUnit's failure exit code

#### Scenario: Service never becomes healthy
- **WHEN** the instance's database does not become healthy within the startup timeout
- **THEN** the CLI exits with the service-startup CLI error code, and its message names the unhealthy service

### Requirement: Output And JUnit Report
The CLI SHALL stream PHPUnit's output to its own stdout and stderr while the run is in progress. With `--junit <host path>` it SHALL write a JUnit XML report to that path, which MAY be outside or inside the worktree because the caller asked for it.

#### Scenario: JUnit report requested
- **WHEN** the agent runs `m2t test --junit /tmp/report.xml app/code/Rancho/Club/Test/Integration`
- **THEN** `/tmp/report.xml` contains a JUnit report of that run after the CLI exits

#### Scenario: No report requested
- **WHEN** the agent runs `m2t test` without `--junit`
- **THEN** no report file is written on the host
