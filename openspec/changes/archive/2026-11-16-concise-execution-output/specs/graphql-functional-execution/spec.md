# Spec Delta

## MODIFIED Requirements

### Requirement: Functional GraphQL command
The CLI SHALL run the selected Magento API-functional GraphQL PHPUnit tests with `m2t graphql` from the selected worktree without manual host or application configuration per run. It SHALL preserve `m2t test` selection, sandbox and report behavior while applying the shared bounded-output contract.

#### Scenario: Target a module or test file
- **WHEN** an operator runs `m2t graphql <path>` from a worktree containing a configured GraphQL functional suite
- **THEN** the CLI resolves the path relative to its Magento `src/`, prepares its own HTTP sandbox and runs only the selected file or directory through that suite

#### Scenario: Pass PHPUnit options and reports
- **WHEN** the operator supplies `--filter`, `--config`, `--junit <host-path>` and `--timings <host-path>` as applicable
- **THEN** the CLI safely forwards PHPUnit options, selects the functional configuration, captures operational output in the host log instead of streaming, and writes requested reports only to the explicit host paths

#### Scenario: Missing or invalid selection
- **WHEN** a test path is missing, outside the permitted Magento tree, or matches no files
- **THEN** the CLI rejects it before reporting any test success

### Requirement: Truthful test result and evidence
The CLI SHALL distinguish preparation failures from PHPUnit results, preserve native PHPUnit diagnostics in its host log and SHALL NOT report an empty discovery as a successful GraphQL validation. Requested JUnit and phase timings SHALL be available on the host when produced, including failed runs.

#### Scenario: Passing, failing and empty runs
- **WHEN** PHPUnit executes at least one test
- **THEN** its exit status is preserved, including a nonzero test failure, and native output is captured in the log rather than streamed
- **WHEN** the selection discovers zero tests
- **THEN** the command fails explicitly rather than treating PHPUnit's possible zero status as a passing validation

#### Scenario: Preparation or execution failure
- **WHEN** a service, preparation, GraphQL readiness or PHPUnit phase fails
- **THEN** the bounded error identifies the phase, status and accessible host log or states why it is unavailable; available timings and JUnit remain collectable without replacing the original failure status with cleanup/reporting status
