## ADDED Requirements

### Requirement: Explicit per-test memory opt-in
A direct `m2t test` invocation SHALL accept `--test-memory` as an M2T option before `--`. Per-test memory measurement SHALL be off by default and SHALL be independent of the run-level PHP memory diagnosis. Batch invocations SHALL reject the option before starting groups.

#### Scenario: Direct run opts in
- **WHEN** the operator passes `--test-memory` before the PHPUnit arguments for a direct integration run
- **THEN** M2T requests per-test measurement for that invocation and preserves the selected tests and forwarded PHPUnit arguments

#### Scenario: Default invocation and other commands
- **WHEN** the operator runs the default direct command, a batch without the option, GraphQL, unit or exec
- **THEN** no per-test memory records or ranking are produced by M2T

### Requirement: Per-test memory stays within the executing process
Each measured test occurrence SHALL record native test identity, including data set where present, and PHP allocation bytes before preparation and after test completion. Growth SHALL be the signed difference between those same-process samples. M2T SHALL mark missing or untrustworthy samples unavailable and SHALL NOT use them in the ranking.

#### Scenario: Isolated test allocates memory
- **WHEN** an isolated test completes with a usable pair of child-process samples
- **THEN** the record shows that child's before and after bytes and difference, without using either endpoint from the parent or a different test occurrence

#### Scenario: No reliable pair was returned
- **WHEN** a test is known from PHPUnit events but neither a complete same-process pair nor a reliable final sample is available, including a child that fails before returning events
- **THEN** the available evidence identifies the test and the missing measurement; it is not treated as zero growth

### Requirement: Private ranking and partial host evidence
The opted-in run SHALL record available samples incrementally in its private host run log. At catchable finalization it SHALL make a bounded summary of the largest positive measured deltas available in that log and distinguish partial or unavailable measurement from a complete report with no positive growth. Detailed test identities SHALL stay in the private log.

#### Scenario: Run is interrupted after recording tests
- **WHEN** an operator interrupts a run after some samples reach the host
- **THEN** those records remain accessible using the run ID without the runner; any emitted ranking uses only completed sample pairs, and the summary marks the report partial

#### Scenario: No summary could be finalized
- **WHEN** a run ends abruptly before host finalization
- **THEN** previously captured complete records remain readable from the private log; the absence of a finalized summary does not imply complete coverage

### Requirement: Measuring memory preserves the integration run
Measurement SHALL preserve PHPUnit selection, configuration, isolation, results, native diagnostics, JUnit, timings and the normal final status. Unsupported or failed observation SHALL remain diagnostic and SHALL NOT change the outcome or cover up an existing run-level failure.

#### Scenario: Observer fails or is unsupported
- **WHEN** the option is present but compatible observation cannot activate or its data cannot be retained or summarized
- **THEN** M2T reports observation unavailable or partial as appropriate, and the run retains its normal output, reports and status

#### Scenario: Measured run passes or fails
- **WHEN** PHPUnit returns success, an assertion failure, a fatal allocation error or an interrupt
- **THEN** M2T retains the result and original exit semantics, including the existing run-level PHP limit and peak diagnostic where applicable
