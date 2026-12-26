# test-run-observability Specification

## Purpose
Gives operators live, trustworthy visibility into what an `m2t test` or
`m2t graphql` run selected, which preparation stage or PHPUnit test is running,
what failed and how long each stage took, in a terminal or a non-TTY CI log,
without changing the run's selection, lifecycle, reports or exit codes.

## Requirements

### Requirement: Run selection announcement
After argument validation and before Docker, image, vendor, lock or service work, `m2t test` and `m2t graphql` SHALL record the validated scope, resolved project configuration and selection in their private host log. Bounded return messages SHALL NOT expose untrusted selection values. Usage errors retain their existing exit codes and concise diagnostics.

#### Scenario: Filtered GraphQL run
- **WHEN** an agent runs `m2t graphql app/code/Vendor/Module/Test/ApiFunctional/GraphQl --filter AddToCartTest` with the initialized defaults
- **THEN** the log names GraphQL, configuration `phpunit_graphql.xml.dist` and the selected filter before the first stage; the caller sees only a bounded result

#### Scenario: Unfiltered integration run
- **WHEN** an agent runs `m2t test app/code/Vendor/Module/Test/Integration`
- **THEN** the log names integration scope, the resolved configuration and selection before the first stage

#### Scenario: Invalid arguments are rejected as today
- **WHEN** `m2t test` is run without any test path in an initialized project
- **THEN** a concise usage diagnostic is printed and the command exits 64 without running Docker

### Requirement: Resolved configuration announcement
Before starting PHPUnit, the runner SHALL record the resolved PHPUnit source in the private operational log using the selected suite's project settings and permitted explicit overrides. It SHALL never report a retired adapter or the private rendered copy as the source of that selection.

#### Scenario: Integration configuration named before PHPUnit
- **WHEN** `m2t test` runs in a worktree initialized with default integration settings and no `--config`
- **THEN** the log names `phpunit.xml.dist` before native PHPUnit output

#### Scenario: Explicit source named before PHPUnit
- **WHEN** a permitted override or project setting selects a custom XML
- **THEN** the log identifies that suite-relative source before native PHPUnit output

### Requirement: Live stage progress
For every applicable long stage that actually runs, the CLI SHALL retain English start and result diagnostics in the log with actual success/failure and valid elapsed duration or explicit unavailability. Skipped stages SHALL NOT be invented. The caller MAY receive only bounded short stage transitions/warnings without repeated heartbeat, independently of `--timings`.

#### Scenario: Waiting for services is visible on success
- **WHEN** instance services take time to become healthy and succeed
- **THEN** the log records services start and success with available duration; caller output remains bounded

#### Scenario: Bounded AMQP recovery succeeds
- **WHEN** readiness recovers the sole failed AMQP service on its one allowed retry
- **THEN** the log records the retry and one successful services result without fabricating a first-attempt terminal failure

#### Scenario: Warm GraphQL run reuses the installation
- **WHEN** a GraphQL run finds valid unchanged installation inputs and clean baseline
- **THEN** the log contains the reuse decision, does not claim dump import, upgrade, DI compile or baseline capture ran, and the caller does not receive their detailed progress

### Requirement: Applicable stages
Captured stage diagnostics SHALL cover runner image acquisition, vendor cache preparation, instance lock wait, service startup and health, and snapshot sync for both commands; platform check, database provisioning, install configuration and PHPUnit for integration; and installation fingerprint, source dump import, configuration import and upgrade, DI compile, cache flush and reindex, baseline capture and restore, HTTP readiness, PHPUnit and post-test data hygiene for GraphQL.

#### Scenario: Cold GraphQL preparation imports the dump
- **WHEN** a GraphQL run rebuilds the installation
- **THEN** the log contains dump import start/result with available elapsed seconds, followed by the applicable later preparation stages

#### Scenario: Sandbox restore after tests is visible
- **WHEN** a GraphQL test run leaves data differing from the clean baseline
- **THEN** the log records data hygiene and baseline restore start/result with available duration

### Requirement: Stage-named failure diagnostics
When a stage fails, the bounded error SHALL name the verified stage, its actual failure status and accessible absolute log path or log unavailability. Original command diagnostics SHALL remain in the private log. A failed stage SHALL NOT be reported as successful, and skipped stages SHALL NOT be announced. Earlier PHPUnit failure SHALL take priority over later hygiene failure for final exit status.

#### Scenario: HTTP readiness failure names the stage
- **WHEN** the GraphQL endpoint does not return valid `storeConfig` JSON within probe timeout
- **THEN** the bounded error names HTTP readiness and status 69, the log retains probe and stage diagnostics, and PHPUnit does not start

#### Scenario: Preparation failure names the stage
- **WHEN** source dump import fails during GraphQL preparation
- **THEN** the bounded error names dump import and status 69, the log retains its diagnostic and partial requested timings remain

#### Scenario: Integration service startup failure
- **WHEN** the integration instance does not become healthy within startup timeout
- **THEN** the bounded error names services and status 69, and the log retains bounded/redacted readiness diagnostics and recovery attempts

#### Scenario: Snapshot source cannot be read
- **WHEN** integration or GraphQL snapshot synchronization cannot read a required source file
- **THEN** the bounded error names snapshot and status 78, the log retains the scope/path diagnostic, later preparation does not run and report-export semantics remain

### Requirement: GraphQL failure attribution and quarantine preserved
The GraphQL bounded host error SHALL identify a verified failing stage, never mislabel post-test hygiene as PHPUnit, and distinguish stage status from final run status when different. Detailed service/Magento excerpts SHALL remain in its log. Missing/invalid ephemeral stage signals SHALL yield generic `test run` and SHALL NOT alter status, reports or sandbox state.

#### Scenario: Post-test baseline restore fails after a passing PHPUnit process
- **WHEN** GraphQL PHPUnit writes passing JUnit but restoring dirty baseline fails
- **THEN** the bounded error names data hygiene and status 69, the log retains restore failure and quarantine diagnostics, sandbox remains `DIRTY`, available JUnit and partial timings export as before

#### Scenario: Restore fails after an earlier PHPUnit failure
- **WHEN** GraphQL PHPUnit exits 1 and subsequent baseline restore fails with a different status
- **THEN** the bounded error distinguishes hygiene failure from final status 1, the log retains both diagnostics, sandbox remains `DIRTY` and available reports remain

#### Scenario: Missing or stale runner signal
- **WHEN** runner fails without an attributable signal for this invocation
- **THEN** bounded error uses `test run` without assuming PHPUnit failed, detailed diagnostics stay in the log and original status is retained

### Requirement: Live per-test PHPUnit progress
When PHPUnit 10 or later reports per-test events, both commands SHALL retain the available start/outcome lines in the private log rather than stream them to caller or CI. No TTY, flag or consumer configuration change is needed. A skipped-before-preparation test MAY have only an outcome line.

#### Scenario: Failing assertion is visible live
- **WHEN** a selected test fails while later tests are pending
- **THEN** the log records `Test Started (<id>)` and `Test Failed (<id>)`, the default return has no per-test lines and exit code is 1

#### Scenario: Non-TTY CI log
- **WHEN** stdout and stderr are piped
- **THEN** detailed selection, stage and per-test lines stay in the host log while caller/CI output stays bounded

#### Scenario: Separate-process test
- **WHEN** a selected test runs in a separate PHP process
- **THEN** its available start/outcome lines appear once in the log and result is unchanged

### Requirement: Per-test line content
Captured per-test lines SHALL use PHPUnit outcome names (passed, failed, errored, skipped, marked incomplete, considered risky, preparation failed) and native test identity, including a data-set suffix. M2T per-test lines SHALL NOT add assertion messages, expected or actual values, diffs, exception messages or telemetry.

#### Scenario: Failure line carries no diagnostics
- **WHEN** a test fails with assertion message and diff
- **THEN** its captured `Test Failed (<id>)` line omits those values, which remain in PHPUnit's native summary in the private log

#### Scenario: Passing assertions do not leak values
- **WHEN** a test asserts on a secret-looking value and passes
- **THEN** no M2T per-test line or bounded result contains that value

#### Scenario: Data-provider test identity
- **WHEN** a test runs with named data set
- **THEN** captured per-test lines use PHPUnit's `Class::method#<data set>` identity

### Requirement: Native PHPUnit output preserved
PHPUnit's native stdout/stderr SHALL remain complete in the private host log, including totals, duration and failure diagnostics, but SHALL NOT stream to default caller output. The consumer's tests and PHPUnit XML SHALL NOT be modified.

#### Scenario: Failing test keeps the native summary
- **WHEN** a run contains one failing test
- **THEN** the log retains native assertion message, diff, file/line, totals and duration; caller sees bounded error and exits 1

### Requirement: Reports and exit codes preserved
Exit codes, JUnit export, GraphQL empty-discovery guard and valid `--timings` reports (header, phase names, number format, exit-code column) SHALL retain semantics on success/failure. Invalid clock evidence SHALL never become valid benchmark evidence. GraphQL PHPUnit stage SHALL close only after empty-discovery guard; zero executable tests SHALL NOT report stage success.

#### Scenario: Reports exported on failure
- **WHEN** a GraphQL run with `--junit` and `--timings` has a failing test
- **THEN** JUnit and timings are written on host as before and command exits 1 with bounded error

#### Scenario: PHPUnit exits zero but discovers no executable tests
- **WHEN** GraphQL filter selects no tests or only skipped tests and PHPUnit exits 0
- **THEN** bounded error names zero discovery and status 64, log retains details, hygiene still runs, JUnit/requested timings retain semantics and command exits 64

#### Scenario: Timings report unchanged
- **WHEN** `--timings` is passed to `m2t test` with valid clock evidence
- **THEN** TSV keeps its header/phase rows and detailed stages are captured in host log rather than streamed

### Requirement: Live progress fails open
If per-test progress cannot activate (missing/unreadable payload or autoloader, incompatible PHPUnit, registration error), the run SHALL record one warning with the reason in its log and execute with the same selection, native output in the log, reports and exit code as without progress. It SHALL NOT substitute verbose output to caller.

#### Scenario: Payload missing from the runner
- **WHEN** progress payload is absent from runner image
- **THEN** one warning is recorded in log, suite runs fully, and exit code/reports remain unchanged

#### Scenario: PHPUnit without the event API
- **WHEN** project's PHPUnit predates version 10
- **THEN** one warning is recorded in log, available stage diagnostics remain, and native log/reports/exit code remain unchanged

### Requirement: Accurate civil-clock millisecond measurements
Shell phase, stage and readiness durations SHALL preserve fractional leading zeros and truncate sub-millisecond precision consistently on supported host and runner date implementations. The clock remains civil time, not monotonic. Existing phase boundaries, TSV header, phase order and exit-code columns SHALL remain unchanged.

#### Scenario: Leading-zero fractions advance within one second
- **WHEN** a phase starts at epoch 1794168367.070 and ends at 1794168367.426
- **THEN** its TSV seconds are `0.356`, not a negative duration or `0.026`, and its original exit code is retained

#### Scenario: Second boundary and sub-millisecond precision
- **WHEN** a phase starts at 1794168367.999999999 and ends at 1794168368.001999999
- **THEN** truncating each endpoint to milliseconds produces `0.002` seconds without rounding or losing fractional zeros

### Requirement: Invalid clock evidence is not a successful measurement
A genuine backwards delta SHALL remain negative with one leading sign and three fractional digits in TSV. Unreadable/malformed clock SHALL produce `invalid` in seconds column and a warning, never zero or stale duration. The bounded result and retained stage/readiness diagnostics SHALL mark duration unavailable in either case. Measurement failure SHALL NOT change functional status, captured native output, cleanup or EXIT finalization.

#### Scenario: Real backwards movement
- **WHEN** clock endpoints are 1794168367.426 then 1794168367.070
- **THEN** TSV contains `-0.356` and original status, bounded result marks duration unavailable and benchmark rejects negative measurement

#### Scenario: Clock read fails or returns nonnumeric output
- **WHEN** clock read fails or returns malformed output during passing/failing command
- **THEN** affected TSV seconds are `invalid`, log warns without raw clock output, benchmark rejects report and command retains original status and lifecycle

### Requirement: Effective PHP memory measurements for integration tests
For a single `m2t test` PHPUnit invocation, M2T SHALL report the observed effective PHP memory limit and the available PHP allocation peak in its bounded result. Both observations SHALL come from the main PHPUnit process, with each missing or invalid measurement explicitly marked unavailable. A failure before reaching PHPUnit SHALL retain its preparation diagnosis.

#### Scenario: The suite overrides the startup memory setting
- **WHEN** the main PHPUnit process applies a selected XML, forwarded `-d` or bootstrap override to `memory_limit`
- **THEN** the result reports the limit observed in that process after the applied changes, including unlimited when effective, and the observed PHP allocation peak in bytes if available

#### Scenario: Memory observation is unavailable
- **WHEN** a PHPUnit launch is reached but its observation is missing, malformed or cannot be attributed to the invocation
- **THEN** the result marks the relevant fields unavailable, never substitutes a configured default, child or shell measurement, and retains the original execution result

### Requirement: Confirmed PHP memory-limit exhaustion
M2T SHALL attribute a failure to PHP memory-limit exhaustion only when there is evidence of a fatal limit exhaustion in the main PHPUnit process of that invocation. The bounded stderr failure SHALL identify the confirmed cause and show the available memory measurements without changing status, native diagnostics in the private log, or report behavior.

#### Scenario: The main PHPUnit process exhausts its limit
- **WHEN** PHP raises an attributable fatal allocation error for the effective memory limit in the running PHPUnit process
- **THEN** the result identifies confirmed PHP memory-limit exhaustion, shows the effective limit and available peak or explicit unavailability, keeps the original failure status and log reference, and retains the native fatal error in the private log

#### Scenario: Another failure resembles exhaustion
- **WHEN** the process exits nonzero without attributable fatal memory-limit evidence, even if a test prints an exhaustion message or a subprocess emits a real one
- **THEN** the result retains the ordinary failure diagnosis and status without claiming PHP memory-limit exhaustion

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
