# Spec Delta

## ADDED Requirements

### Requirement: Accurate civil-clock millisecond measurements
Shell phase, stage and readiness durations SHALL preserve fractional leading zeros and truncate sub-millisecond precision consistently on supported host and runner date implementations. The clock remains civil time, not monotonic. Existing phase boundaries, TSV header, phase order and exit-code columns SHALL remain unchanged.

#### Scenario: Leading-zero fractions advance within one second
- **WHEN** a phase starts at epoch 1794168367.070 and ends at 1794168367.426
- **THEN** its TSV seconds are `0.356`, not a negative duration or `0.026`, and its original exit code is retained

#### Scenario: Second boundary and sub-millisecond precision
- **WHEN** a phase starts at 1794168367.999999999 and ends at 1794168368.001999999
- **THEN** truncating each endpoint to milliseconds produces `0.002` seconds without rounding or losing fractional zeros

### Requirement: Invalid clock evidence is not a successful measurement
A genuine backwards delta SHALL remain negative with one leading sign and three fractional digits in TSV. An unreadable or malformed clock SHALL produce `invalid` in the seconds column and a warning, never zero or a stale duration. Live stage/readiness output SHALL identify the duration as unavailable for either case. Measurement failure SHALL NOT change functional status, streams, cleanup or EXIT finalization.

#### Scenario: Real backwards movement
- **WHEN** clock endpoints are 1794168367.426 then 1794168367.070
- **THEN** the TSV row contains `-0.356` and the original phase status, live output marks duration unavailable, and the benchmark rejects the negative measurement

#### Scenario: Clock read fails or returns nonnumeric output
- **WHEN** a clock read fails or returns malformed output during a passing or failing command
- **THEN** affected TSV seconds are `invalid`, diagnostics warn without echoing the raw output, the benchmark rejects the report, and the command keeps its original status and lifecycle

## MODIFIED Requirements

### Requirement: Live stage progress
For every applicable long stage that actually runs, the CLI SHALL print an English start line on stderr when the stage begins and exactly one result line when it ends, stating success or failure and the measured elapsed duration, or explicitly unavailable duration if clock evidence is invalid. Stages whose work is skipped SHALL NOT be announced. Stage lines SHALL be printed whether or not `--timings` is requested.

#### Scenario: Waiting for services is visible on success
- **WHEN** the instance services take time to become healthy and then succeed
- **THEN** stderr shows a services start line before the wait and a success line with the wait duration after it

#### Scenario: Bounded AMQP recovery succeeds
- **WHEN** either command's service readiness recovers the sole failed AMQP service on its one allowed retry
- **THEN** stderr shows one services start line and one success result after the retry, while the existing recovery announcement remains visible and no failed services result is printed for the first attempt

#### Scenario: Warm GraphQL run reuses the installation
- **WHEN** a GraphQL run finds valid, unchanged installation inputs and a clean baseline
- **THEN** no source dump import, upgrade, DI compile or baseline capture stage is announced, and the existing reuse decision line is still printed

### Requirement: Reports and exit codes preserved
Exit codes, JUnit export, the GraphQL empty-discovery guard and valid `--timings` reports (header, phase names, number format and exit-code column) SHALL keep their current semantics, on success and on failure. Invalid clock evidence SHALL use the explicit invalid-measurement behavior, never become valid benchmark evidence. The GraphQL PHPUnit stage SHALL close only after the empty-discovery guard has run; an empty or skipped-only selection returning 64 SHALL NOT produce a PHPUnit success stage line.

#### Scenario: Reports exported on failure
- **WHEN** a GraphQL run with `--junit` and `--timings` has a failing test
- **THEN** the JUnit file and the timings report are written on the host as before and the command exits 1

#### Scenario: PHPUnit exits zero but discovers no executable tests
- **WHEN** a GraphQL filter selects no tests, or only skipped tests, and PHPUnit exits 0
- **THEN** stderr prints the existing empty-discovery diagnostic and a PHPUnit stage failure line with status 64 rather than a success line; hygiene still runs, the JUnit and requested timings retain their existing semantics, and the command exits 64

#### Scenario: Timings report unchanged
- **WHEN** an operator passes `--timings` to `m2t test` with valid clock evidence
- **THEN** the TSV report has the same header and phase rows as before this change while stage lines also appear on stderr
