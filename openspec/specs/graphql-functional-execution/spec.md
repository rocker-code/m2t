# graphql-functional-execution Specification

## Purpose
Enables one-command, real HTTP Magento GraphQL functional tests from a worktree while exposing trustworthy results, reports and failure diagnostics.

## Requirements

### Requirement: Functional GraphQL command
The CLI SHALL run the selected Magento API-functional GraphQL PHPUnit tests with `m2t graphql` from the initialized worktree using its project configuration without manual host or application configuration per run. It SHALL preserve `m2t test` selection, sandbox and report behavior while applying the shared bounded-output contract. Legacy GraphQL adapter selection SHALL be rejected.

#### Scenario: Target a module or test file
- **WHEN** an operator runs `m2t graphql <path>` from a worktree containing a configured GraphQL functional suite
- **THEN** the CLI resolves the path relative to its Magento root, prepares its own HTTP sandbox and runs only the selected file or directory through that suite

#### Scenario: Pass PHPUnit options and reports
- **WHEN** the operator supplies `--filter`, `--config`, `--junit <host-path>` and `--timings <host-path>` as applicable
- **THEN** the CLI safely forwards PHPUnit options, accepts only the configured functional XML for `--config`, captures operational output in the host log instead of streaming, and writes requested reports only to the explicit host paths

#### Scenario: Missing or invalid selection
- **WHEN** a test path is missing, outside the permitted Magento tree, or matches no files
- **THEN** the CLI rejects it before reporting any test success

#### Scenario: Retired selectors
- **WHEN** a GraphQL invocation includes `--adapter NAME`, `--adapter=NAME` or a nonempty `M2T_GRAPHQL_ADAPTER`
- **THEN** the CLI refuses the obsolete option with exit 64 or the obsolete environment setting with exit 78 before Docker, with migration guidance and no legacy fallback
- **AND** E2E `up --adapter NAME` retains its separate meaning

### Requirement: Real GraphQL readiness
The command SHALL establish that the sandbox serves a valid GraphQL response before running PHPUnit; an open port or a successful homepage alone SHALL NOT establish readiness.

#### Scenario: Responsive Magento GraphQL endpoint
- **WHEN** services and the HTTP runtime respond to a lightweight GraphQL operation with a valid GraphQL payload
- **THEN** the selected test run begins against that sandbox's endpoint

#### Scenario: Endpoint unavailable or invalid
- **WHEN** the endpoint is unreachable, returns a non-GraphQL payload or fails readiness within a bounded timeout
- **THEN** the command stops before PHPUnit and reports the failed phase and HTTP/service diagnostics as an environment failure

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

### Requirement: Reproducible first and repeated run evidence
The command SHALL distinguish first-run setup from reused phases and record reasons for invalidation without claiming an unmeasured speed guarantee.

#### Scenario: Equivalent workload measurement
- **WHEN** first and repeated runs execute the same selected tests under recorded application revision, runner image and resources
- **THEN** phase reports separate image/vendor, service readiness, synchronization, Magento preparation/update, PHPUnit bootstrap and cases, and include test counts and cache/reuse decisions without adding nested phases twice
