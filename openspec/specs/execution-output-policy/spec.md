# execution-output-policy Specification

## Purpose
Provides a bounded, truthful command result while retaining the full operational transcript as private, persistent host evidence for investigation on demand.

## Requirements

### Requirement: Bounded operational result for execution commands
`m2t test`, `graphql`, `unit` and `exec` SHALL return only bounded operational summaries or errors, without raw program output, per-test lines, repeating heartbeats or mandatory ANSI. They SHALL NOT offer a verbose or streaming mode or start a reader automatically. The sole exception to #46's streaming prohibition SHALL be explicit follow in the separate `m2t logs` command.

#### Scenario: Four successful invocations
- **WHEN** any of the four commands completes successfully while its preparation or program generates extensive output
- **THEN** the caller receives an execution identifier, actual state and available duration, plus a proven test count only for test commands; the full output is retained outside the return

#### Scenario: Program output flags
- **WHEN** a user forwards PHPUnit options or arguments after `exec --` requesting verbose program output
- **THEN** arguments reach the program unchanged, its output goes into the log, and the M2T return remains bounded

#### Scenario: Slow stage
- **WHEN** preparation takes a long time
- **THEN** the caller may receive a bounded short stage transition or warning without recurring heartbeat or per-test output

#### Scenario: Separate reader
- **WHEN** an operator follows a private log in another terminal
- **THEN** only the reader returns the requested bytes; the producer retains its bounded stderr, actual status, log availability, reports and cleanup behavior

### Requirement: Persistent complete operational evidence
The four commands SHALL capture operational stdout and stderr in a private host log from the earliest capturable execution stage through catchable finalization, independent of temporary containers, and SHALL disclose whether the log is complete, partial or unavailable.

#### Scenario: Preparation failure before container start
- **WHEN** validation or image/vendor preparation fails before the test or tool container starts
- **THEN** available diagnostic output is captured in a persistent host log and the failure identifies its absolute host path when accessible

#### Scenario: Cleanup and interruption
- **WHEN** an invoked process fails or a catchable signal interrupts it and temporary resources are cleaned
- **THEN** its available transcript remains readable after cleanup, the result is failed or interrupted rather than passed, and incomplete capture is not called complete

#### Scenario: Log I/O failure
- **WHEN** log creation, append, drain or final publication fails
- **THEN** the caller gets an explicit logging/evidence failure, never a claim that a complete accessible log exists or that unverified tests passed; the original nonzero functional status remains authoritative

### Requirement: Truthful failure and result channels
Operational summaries and errors SHALL use stderr; explicitly requested result data from other public commands SHALL retain their documented data channel. Failures SHALL report the known stage, actual exit code and absolute accessible host log path or explicitly state that no accessible log could be guaranteed.

#### Scenario: Tool failure and result data
- **WHEN** `m2t exec -- <tool>` exits nonzero and a separate data-returning command such as `db:sql` is used
- **THEN** exec reports its original status and log on stderr without leaking tool output; SQL result rows remain visible as data, not treated as operational log

#### Scenario: Unknown count or clock
- **WHEN** JUnit or the duration clock is missing or invalid
- **THEN** the summary marks counts or duration unavailable rather than inventing zero tests or a measurement

#### Scenario: Zero executable tests
- **WHEN** PHPUnit selects no executable tests or only skipped tests
- **THEN** the existing nonzero discovery guard and report semantics remain; the summary never presents the selection as a passed test run
