# test-run-observability Specification

## Purpose
Gives operators live, trustworthy visibility into what an `m2t test` or
`m2t graphql` run selected, which preparation stage or PHPUnit test is running,
what failed and how long each stage took, in a terminal or a non-TTY CI log,
without changing the run's selection, lifecycle, reports or exit codes.

## Requirements

### Requirement: Run selection announcement
After argument validation and before any Docker, image, vendor, lock or service work, `m2t test` and `m2t graphql` SHALL print one English line on stderr naming the scope (integration or GraphQL), the adapter and configuration for GraphQL, and the selection as given by the user (test paths and PHPUnit options such as `--filter`, after m2t's `src/` prefix normalization). Usage errors keep their current diagnostics and exit codes.

#### Scenario: Filtered GraphQL run
- **WHEN** an operator runs `m2t graphql --adapter rancho app/code/Rancho/Club/Test/ApiFunctional/GraphQl --filter RanchoClub`
- **THEN** stderr shows, before any stage line, a line naming GraphQL, adapter `rancho`, configuration `phpunit-rancho-graphql.xml.dist` and the selection `app/code/Rancho/Club/Test/ApiFunctional/GraphQl --filter RanchoClub`

#### Scenario: Unfiltered integration run
- **WHEN** an operator runs `m2t test app/code/Rancho/Club/Test/Integration`
- **THEN** stderr shows, before any stage line, a line naming the integration scope and the selection `app/code/Rancho/Club/Test/Integration`

#### Scenario: Invalid arguments are rejected as today
- **WHEN** `m2t test` is run without any test path
- **THEN** the existing usage diagnostic is printed and the command exits 64 without a selection line or any Docker call

### Requirement: Resolved configuration announcement
Before starting PHPUnit, the runner SHALL print the PHPUnit configuration it resolved, using the existing configuration precedence unchanged.

#### Scenario: Integration configuration named before PHPUnit
- **WHEN** `m2t test` runs in a worktree with `phpunit-rancho.xml.dist` and no `--config`
- **THEN** stderr shows a line naming `phpunit-rancho.xml.dist` before any PHPUnit output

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

### Requirement: Applicable stages
The announced stages SHALL cover runner image acquisition, vendor cache preparation, instance lock wait, service startup and health, and snapshot synchronization for both commands; platform check, database provisioning, install configuration and PHPUnit for integration; and installation fingerprint, source dump import, configuration import and upgrade, DI compile, cache flush and reindex, baseline capture, baseline restore, HTTP readiness, PHPUnit and post-test data hygiene for GraphQL.

#### Scenario: Cold GraphQL preparation imports the dump
- **WHEN** a GraphQL run must rebuild the installation
- **THEN** stderr shows a start line for the source dump import before the import runs and a success line with its elapsed seconds after it ends, followed by the same pair for each later preparation stage

#### Scenario: Sandbox restore after tests is visible
- **WHEN** a GraphQL test run leaves data that differs from the clean baseline
- **THEN** stderr shows data hygiene starting, baseline restore starting and ending with its duration, and the data hygiene result after restore

### Requirement: Stage-named failure diagnostics
When an announced stage fails, its result line SHALL name the stage and its failure status, and the original command diagnostics SHALL remain visible. A failing stage SHALL NOT be reported as succeeded, and later stages that do not run SHALL NOT be announced. The final exit code SHALL preserve existing precedence: an earlier PHPUnit failure takes priority over a later GraphQL hygiene failure.

#### Scenario: HTTP readiness failure names the stage
- **WHEN** the GraphQL endpoint does not return valid `storeConfig` JSON within the probe timeout
- **THEN** stderr shows the readiness start line, the existing probe diagnostic, a failure line naming HTTP readiness with status 69 and a summary naming that stage, and the command exits 69 without starting PHPUnit

#### Scenario: Preparation failure names the stage
- **WHEN** the source dump import fails during GraphQL preparation
- **THEN** stderr shows the dump import start line, the existing `source dump import failed` diagnostic and a failure line for that stage, and the command exits 69 with the partial timings report retained when requested

#### Scenario: Integration service startup failure
- **WHEN** the integration instance does not become healthy within the startup timeout
- **THEN** stderr shows the services start line, the existing bounded and redacted readiness diagnostic naming failed services and recovery attempts, one services failure result line, and `m2t test` exits 69

#### Scenario: Snapshot source cannot be read
- **WHEN** integration or GraphQL snapshot synchronization cannot read a required source file
- **THEN** stderr shows one snapshot failure result and retains the existing diagnostic naming the snapshot scope and path; the command exits 78 without announcing later preparation, while existing report-export semantics remain unchanged

### Requirement: GraphQL failure attribution and quarantine preserved
The GraphQL host summary SHALL identify a verified failing stage before its existing service and Magento log excerpts, never mislabel a post-test hygiene failure as PHPUnit. If the stage status differs from the final run status, it SHALL report both. If the ephemeral runner stage signal is unavailable or invalid, the summary SHALL use generic `test run`; that signal SHALL NOT alter the status, reports or sandbox state.

#### Scenario: Post-test baseline restore fails after a passing PHPUnit process
- **WHEN** GraphQL PHPUnit produced JUnit successfully but restoring a dirty baseline fails
- **THEN** stderr contains baseline restore start and failure lines with duration and its actual failure status, the original restore diagnostic and quarantine warning, a data hygiene failure line and a host summary naming data hygiene rather than PHPUnit; the sandbox remains `DIRTY`, available JUnit and partial timings export as before, and the command exits 69

#### Scenario: Restore fails after an earlier PHPUnit failure
- **WHEN** GraphQL PHPUnit exits 1 and subsequent baseline restore fails with a different status
- **THEN** stderr names both baseline restore and data hygiene as failed, the host summary names data hygiene and distinguishes its stage status from the final status, the sandbox remains `DIRTY`, available JUnit and partial timings are retained, and the command still exits with the original PHPUnit status 1

#### Scenario: Missing or stale runner signal
- **WHEN** the test runner fails without an attributable signal for this invocation
- **THEN** the host uses `test run` in the failure summary without assuming PHPUnit failed, still prints existing diagnostics and returns the original status

### Requirement: Live per-test PHPUnit progress
When the project runs PHPUnit 10 or later, both commands SHALL print on stderr, while PHPUnit is running, one line when each test starts and one line for each outcome PHPUnit reports for it, with no TTY, no user flag and no change to the consumer's PHPUnit configuration. A test PHPUnit skips before preparing it MAY show only its outcome line.

#### Scenario: Failing assertion is visible live
- **WHEN** a selected test fails an assertion while later tests are still pending
- **THEN** stderr shows `Test Started (<id>)` and `Test Failed (<id>)` for it before the PHPUnit process exits, and the command exits 1

#### Scenario: Non-TTY CI log
- **WHEN** either command runs with stdout and stderr redirected to a pipe, as in GitHub Actions
- **THEN** the selection, stage and per-test lines reach the log while the run is in progress

#### Scenario: Separate-process test
- **WHEN** a selected test runs in a separate PHP process
- **THEN** its start and outcome lines appear exactly once and the run result is unchanged

### Requirement: Per-test line content
Per-test lines SHALL use PHPUnit's outcome names (passed, failed, errored, skipped, marked incomplete, considered risky, preparation failed) and PHPUnit's native test identity, the same identity PHPUnit reports in its summary and JUnit, including a data-set suffix when present. They SHALL NOT include assertion messages, expected or actual values, diffs, exception messages or telemetry.

#### Scenario: Failure line carries no diagnostics
- **WHEN** a test fails with an assertion message and a diff
- **THEN** its `Test Failed (<id>)` line contains neither, and both remain in PHPUnit's native summary on stdout

#### Scenario: Passing assertions do not leak values
- **WHEN** a test asserts on a secret-looking value and passes
- **THEN** no per-test or m2t line contains that value

#### Scenario: Data-provider test identity
- **WHEN** a test runs with a named data set
- **THEN** its lines show the same `Class::method#<data set>` identity PHPUnit uses in its own output

### Requirement: Native PHPUnit output preserved
PHPUnit's native stdout SHALL be unchanged: progress, totals, duration and original failure diagnostics (message, assertion diff, file and line or stack trace). All new lines SHALL go to stderr. PHPUnit stderr output not produced by this capability SHALL be preserved. The consumer's tests and PHPUnit XML SHALL NOT be modified.

#### Scenario: Failing test keeps the native summary
- **WHEN** a run contains one failing test
- **THEN** stdout contains PHPUnit's failure summary with the assertion message, diff and file and line, the totals line and the duration, and the command exits 1

### Requirement: Reports and exit codes preserved
Exit codes, JUnit export, the GraphQL empty-discovery guard and valid `--timings` reports (header, phase names, number format and exit-code column) SHALL keep their semantics, on success and on failure. Invalid clock evidence SHALL use the explicit invalid-measurement behavior, never become valid benchmark evidence. The GraphQL PHPUnit stage SHALL close only after the empty-discovery guard has run; an empty or skipped-only selection returning 64 SHALL NOT produce a PHPUnit success stage line.

#### Scenario: Reports exported on failure
- **WHEN** a GraphQL run with `--junit` and `--timings` has a failing test
- **THEN** the JUnit file and the timings report are written on the host as before and the command exits 1

#### Scenario: PHPUnit exits zero but discovers no executable tests
- **WHEN** a GraphQL filter selects no tests, or only skipped tests, and PHPUnit exits 0
- **THEN** stderr prints the existing empty-discovery diagnostic and a PHPUnit stage failure line with status 64 rather than a success line; hygiene still runs, the JUnit and requested timings retain their existing semantics, and the command exits 64

#### Scenario: Timings report unchanged
- **WHEN** an operator passes `--timings` to `m2t test` with valid clock evidence
- **THEN** the TSV report has the same header and phase rows as before this change while stage lines also appear on stderr

### Requirement: Live progress fails open
If per-test progress cannot activate (payload missing or unreadable, project autoloader missing, PHPUnit without the event API, or registration error), the run SHALL print exactly one `m2t: warning:` line saying per-test progress is disabled and why, and SHALL run PHPUnit with the same selection, stdout, reports and exit code as without this capability. Selection and stage lines SHALL still be printed.

#### Scenario: Payload missing from the runner
- **WHEN** the live-progress payload is absent from the runner image
- **THEN** one warning is printed, the suite runs fully, and the exit code and reports equal those of a run without live progress

#### Scenario: PHPUnit without the event API
- **WHEN** the project's PHPUnit predates PHPUnit 10
- **THEN** one warning is printed, stage lines still appear, and stdout, reports and exit code are unchanged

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
