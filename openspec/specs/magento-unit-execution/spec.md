# magento-unit-execution Specification

## Purpose
Enables isolated execution of Magento unit tests from a developer's selected worktree with compatible dependencies, live feedback and a trustworthy result, without starting integration services.

## Requirements

### Requirement: Magento unit command and selection
`m2t unit` SHALL resolve the selected initialized worktree, accept one or more files or directories relative to its Magento root and run those tests with the project's unit configuration, defaulting to `dev/tests/unit/phpunit.xml.dist`. It SHALL accept an explicitly requested safe unit configuration and pass supported PHPUnit options and their values as argv without shell evaluation.

#### Scenario: Run a real class from any subdirectory
- **WHEN** the operator invokes `m2t unit app/code/Vendor/Module/Test/Unit/Model/OrderTest.php` from a subdirectory of that Magento worktree
- **THEN** the matching class runs under the Magento unit bootstrap with the configured unit XML, without requiring host PHP or manual mounts

#### Scenario: Explicit worktree, configuration and filter
- **WHEN** the operator invokes `m2t --worktree <other-worktree> unit --config <unit-configuration> app/code/Vendor/Module/Test/Unit --filter <method>`
- **THEN** selection, configuration and filter refer to that worktree's snapshot, the XML resolves under its unit suite and the filter value reaches PHPUnit unchanged
- **AND** the override leaves the configured path and all checkout files unchanged

#### Scenario: Missing or invalid selection
- **WHEN** a test path is missing, outside the configured Magento root, matches no files or the requested unit configuration is absent
- **THEN** the command fails with an actionable selection/configuration diagnostic and does not report test success

#### Scenario: Unit suite only
- **WHEN** an initialized root or nested installation has only the native unit test inputs
- **THEN** `unit` runs without generated suite files, integration templates, a GraphQL template or dump, or application services

### Requirement: Service-free, isolated current code
The unit command SHALL use current source, including uncommitted edits, in its own writable execution workspace while preserving the host worktree, Git index and permissions. It SHALL reuse the environment's PHP/dependency preparation, discard invocation-specific mutations, and SHALL NOT start Magento installation, MariaDB, OpenSearch, RabbitMQ or Valkey or consume another scope's mutable sandbox.

#### Scenario: Repeated run after an uncommitted edit
- **WHEN** a test is edited or added without a commit and the same command is repeated
- **THEN** the second invocation runs the new code, not a stale snapshot, and neither invocation writes into the original worktree

#### Scenario: Distinct worktrees and no heavy services
- **WHEN** two worktrees with different test code are selected in successive or concurrent unit runs
- **THEN** each run executes its own source without cross-contamination, and neither brings up integration/GraphQL services or reuses their mutable sandbox

#### Scenario: Cleanup after interruption or failure
- **WHEN** PHPUnit fails, preparation fails or the operator interrupts a run
- **THEN** M2T stops that invocation's attributed process and cleans its scratch without deleting the persistent environment, another run's resources or the original worktree

### Requirement: Compatible dependency reuse and credential boundary
Unit SHALL reuse the environment's complete installed dependency revision for unchanged tracked inputs, including manifest, lock, runner and local path packages. Incompatible or incomplete dependencies SHALL be prepared separately before execution. The final test process SHALL receive neither Composer credentials, database administration credentials, host credential mounts nor Docker socket access.

#### Scenario: Cache hit and incompatible lock
- **WHEN** one unit run completes and repeats with unchanged tracked inputs, then repeats after a lock or image change
- **THEN** the warm run reuses prepared dependencies without install and the changed inputs select or prepare a new compatible revision

#### Scenario: Preparation cannot complete
- **WHEN** credentials are missing for a required build or dependency platform requirements cannot be met
- **THEN** M2T reports the existing distinct vendor/platform preparation failure and does not start PHPUnit or claim tests passed

#### Scenario: Exec prepared dependencies first
- **WHEN** exec prepared the same dependency revision before a unit invocation
- **THEN** unit uses that installed revision without installing it again or importing exec's mutable scratch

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
