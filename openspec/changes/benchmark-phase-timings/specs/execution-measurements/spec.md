## ADDED Requirements
### Requirement: Opt-in phase reports
M2T SHALL accept `test --timings <host-path>` and write elapsed seconds and exit codes for completed sequential phases without changing test semantics or requiring Python on the local host.

#### Scenario: PHPUnit fails
- **WHEN** PHPUnit returns a nonzero status during a timed execution
- **THEN** the report records that status and M2T returns the original status

#### Scenario: Preparation fails
- **WHEN** preparation fails before PHPUnit
- **THEN** completed measurements remain available and the run is not reported as successful

### Requirement: Pipeline baseline
The manual benchmark workflow SHALL run the same fixed two-test scenario twice in one instance, publish phase/JUnit/bootstrap measurements and environment identity, and preserve the application cleanup configuration.

#### Scenario: Valid measurements
- **WHEN** both executions pass the two tests and produce all required measurements
- **THEN** the GitHub summary compares the first execution with the repeated one and artifacts retain the raw data

#### Scenario: Missing or failed scenario
- **WHEN** execution fails, tests are skipped or required reports are missing
- **THEN** the job fails and available artifacts are still uploaded

#### Scenario: Slow execution
- **WHEN** the scenario completes successfully with valid measurements
- **THEN** no performance budget is applied in this change
