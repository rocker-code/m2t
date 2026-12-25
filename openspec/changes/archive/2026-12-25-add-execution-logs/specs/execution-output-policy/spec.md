# Spec Delta

## MODIFIED Requirements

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
