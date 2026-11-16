# magento-unit-execution Specification

## Purpose
Enables isolated execution of Magento unit tests from a developer's selected worktree with compatible dependencies, live feedback and a trustworthy result, without starting integration services.

## Requirements

### Requirement: Magento unit command and selection
`m2t unit` SHALL resolve the selected Magento worktree using the existing `src/` layout, accept one or more unit-test files or directories relative to `src/`, and run the selected tests with the worktree's `dev/tests/unit/phpunit.xml.dist` by default. It SHALL accept an explicitly requested configuration and pass supported PHPUnit options and their values as argv, without shell evaluation.

#### Scenario: Run a real class from any subdirectory
- **WHEN** the operator invokes `m2t unit app/code/Rancho/PagBankPayment/Test/Unit/Model/Gateway/Command/PagBankOrderCommandTest.php` from a subdirectory of that Magento worktree
- **THEN** the matching class runs under the Magento unit bootstrap with the default unit configuration, without requiring host PHP or manual mounts

#### Scenario: Explicit worktree, configuration and filter
- **WHEN** the operator runs `m2t --worktree <other-worktree> unit --config <unit-configuration> app/code/Vendor/Module/Test/Unit --filter <method>`
- **THEN** selection, configuration and filter refer to that worktree's snapshot, and the filter value reaches PHPUnit unchanged

#### Scenario: Missing or invalid selection
- **WHEN** no test path is supplied, a path does not exist within the selected `src/` snapshot, a requested unit configuration is absent or a path attempts to escape the Magento source
- **THEN** the command fails with an actionable selection/configuration diagnostic and does not report test success

### Requirement: Service-free, isolated current code
The unit command SHALL use the selected worktree's current code, including uncommitted edits, without modifying its content, Git index, owner or permissions. It SHALL provide a writable disposable execution area while keeping the original source read-only and SHALL NOT start Magento installation, MariaDB, OpenSearch, RabbitMQ or Valkey.

#### Scenario: Repeated run after an uncommitted edit
- **WHEN** a test is edited or added without a commit and the same command is repeated
- **THEN** the second invocation runs the new code, not a stale snapshot, and neither invocation writes into the original worktree

#### Scenario: Distinct worktrees and no heavy services
- **WHEN** two worktrees with different test code are selected in successive or concurrent unit runs
- **THEN** each run executes its own source without cross-contamination, and neither brings up integration/GraphQL services or reuses their mutable sandbox

#### Scenario: Cleanup after interruption or failure
- **WHEN** PHPUnit fails, preparation fails or the operator interrupts a run
- **THEN** m2t cleans up that invocation's disposable container and writable code area without deleting another run's resources or the original worktree

### Requirement: Compatible dependency reuse and credential boundary
The unit command SHALL reuse the existing complete Composer vendor cache only for matching `composer.json`, `composer.lock` and runner image identity. An incompatible or incomplete entry SHALL be rebuilt using the existing isolated credential-bearing preparation, while the final unit-test process SHALL NOT receive Composer credentials, a host credential mount or the Docker socket.

#### Scenario: Cache hit and incompatible lock
- **WHEN** one unit run completes and is repeated with the same lock/image, then repeated after a lock or image change
- **THEN** the compatible cache is reused for the first repetition and a different compatible entry is selected or prepared after the change

#### Scenario: Preparation cannot complete
- **WHEN** credentials are missing for a cache miss or dependency platform requirements cannot be met
- **THEN** the command reports the vendor/platform preparation failure with its existing distinct exit status and does not start PHPUnit or claim tests passed

### Requirement: Observable, trustworthy unit results
The command SHALL retain the resolved target and applicable image, cache, snapshot, PHPUnit and cleanup stages in a persistent private host log. It SHALL return only bounded stderr transitions for long stages and a final summary/error with equivalent ID, available duration and log status. Native PHPUnit stdout/stderr SHALL be captured, not streamed. It SHALL retain PHPUnit failure status, fail on zero executable tests even if PHPUnit exits zero, and write a host JUnit report when requested.

#### Scenario: Passing, failing and empty filters
- **WHEN** PHPUnit passes a nonempty selection, fails an assertion, or returns zero after a filter selects no executable test
- **THEN** m2t returns success, the PHPUnit failure status, or a nonzero selection status respectively, with distinct bounded diagnostics and an accessible log when capture succeeded

#### Scenario: Native output and delayed non-TTY failure
- **WHEN** preparation and a test run take time and then fail while stdout and stderr are piped
- **THEN** no raw PHPUnit output is emitted by default, the persistent log retains the available stage and native output, the error identifies failing stage, status and log, and M2T diagnostics do not emit secrets

#### Scenario: Optional report and existing commands
- **WHEN** `--junit <host-path>` is supplied and the unit test fails, or existing `m2t test`/`m2t graphql` commands run
- **THEN** the unit report is exported if produced without masking the failure status; the existing commands retain their selection, service, report and exit-code behavior
