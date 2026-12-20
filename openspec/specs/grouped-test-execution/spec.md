# grouped-test-execution Specification

## Purpose
Runs an explicit project-owned integration selection in ordered groups with durable, truthful coverage and result evidence, including safe recovery after interruption.

## Requirements

### Requirement: Explicit project manifest
`m2t test --manifest <file>` SHALL accept `m2t.test-manifest` version 1 JSON containing a selected file-pattern list and ordered uniquely named groups. It SHALL resolve files relative to the configured Magento root before any group executes, preserve supported PHPUnit filters and resolved configuration, and reject mixed positional selections, unknown fields, unsafe paths and unsupported options with exit 64.

#### Scenario: Project selection runs without copied commands
- **WHEN** a valid manifest selects files and partitions them into two ordered groups
- **THEN** one command resolves and records that selection and runs those groups using the same configuration and filters
- **AND** a safe manifest configuration takes precedence, otherwise the same integration configuration as a direct test is used

#### Scenario: Invalid manifest is not executed
- **WHEN** JSON is malformed, has duplicate keys, an unknown version or field, an empty group, unsupported options or a path escaping the Magento root
- **THEN** the command exits 64 before starting any group and identifies the validation problem without evaluating manifest text

#### Scenario: Root or configured suite changes on resume
- **WHEN** a batch is resumed after the resolved application root or selected integration configuration changes
- **THEN** equivalence verification refuses reuse with exit 78 before launching any child and retains the previous ledger

### Requirement: Exact selection partition
The union of resolved group files SHALL equal the independently resolved selected files, with each selected file assigned once. Missing matches, duplicate assignments and omitted or extra files SHALL be explicit pre-execution errors. The project remains responsible for the intended selection; a valid partition SHALL NOT imply that the selection is the project's full required suite.

#### Scenario: Omitted duplicate extra and nonexistent files
- **WHEN** the manifest omits a selected file, repeats a file through overlapping patterns, includes an unselected file or names a nonexistent file
- **THEN** validation exits 64 with the discrepancy and no group executes

### Requirement: Sequential isolated execution
Groups sharing the integration instance SHALL run sequentially under its existing exclusive lock, including the gaps between groups. The batch SHALL stop at the first nonzero child exit or unverifiable evidence and mark later groups `not_started` with a reason. It SHALL preserve source read-only mounts, service readiness, fixture isolation and existing cleanup policy.

#### Scenario: Group fails with more work pending
- **WHEN** the second of three groups exits 1
- **THEN** the first group's evidence remains, the second records exit 1 and the third is `not_started`; no parallel execution or automatic retry occurs

#### Scenario: Contention and cleanup during a batch
- **WHEN** another command or teardown targets the same instance while a batch owns its lock
- **THEN** existing wait or `--no-wait` busy behavior applies and that command cannot interleave execution or remove active batch resources

### Requirement: Durable batch and child evidence
Each accepted batch SHALL receive a unique batch ID and private host directory outside worktrees and Docker volumes, with a versioned ledger, resolved selection, child run IDs and attributable reports. Completed evidence SHALL survive down, reset, gc of instances and pruning of original child run records. Missing or unsafe artifacts SHALL remain explicit rather than being borrowed from previous runs.

#### Scenario: Teardown after a completed group
- **WHEN** the instance is removed and the original terminal child run is later explicitly pruned
- **THEN** the batch ledger and its copied completed log, JUnit and timings remain available and integrity-verifiable

#### Scenario: Registry or artifact capture is unavailable
- **WHEN** a child exits zero but its final run record, attributed receipt or JUnit cannot be verified and retained
- **THEN** the batch stops as incomplete, records the zero child exit separately and never claims successful complete coverage

### Requirement: Selected submitted and reported coverage
The ledger SHALL distinguish selected files, runner-confirmed submitted files, JUnit-reported files and pending or unobserved files. Skipped cases SHALL be reported as skips, not passes or executable-test proof. Filters SHALL remain effective; a file with no report evidence after filtering SHALL be `not_observed`, never silently removed from the intended selection.

#### Scenario: A filter selects no cases in one file
- **WHEN** the runner submitted two files but JUnit reports cases from only one
- **THEN** both remain selected and submitted, the other is explicitly `not_observed`, and file coverage is incomplete rather than inferred from exit zero

#### Scenario: Skip-only file
- **WHEN** JUnit identifies a selected file whose cases are all skipped
- **THEN** that file is reported with skips, not claimed to have executed passing assertions, and the aggregate preserves the skip counts

### Requirement: Truthful aggregate reports
The batch SHALL publish per-group outcomes and a summary with tests, assertions, failures, errors and skipped counts from validated leaf suites only. Totals SHALL be marked partial if any required report or group is incomplete; unknown counts SHALL NOT become zero. Aggregate JUnit SHALL contain original verified suites without fabricated passing cases and SHALL identify excluded or missing group reports in the ledger.

#### Scenario: Nested suites and a missing report
- **WHEN** one group produces nested JUnit suites and another produces no valid JUnit
- **THEN** the known group's counts are summed once, the other group's counts are null, aggregate completeness is false and the missing report is named

#### Scenario: Failure and skips coexist
- **WHEN** valid child reports contain failures and inherited skips
- **THEN** both remain visible in per-group and aggregate evidence and the batch fails regardless of earlier passing groups

### Requirement: Aggregate exit semantics
The batch SHALL exit 0 only for complete verified groups with child exit 0, no failures/errors and all selected files accounted for in report evidence. It SHALL preserve the first nonzero child exit, return 130 for a controlled interruption when no earlier failure exists, and return 69 for evidence incompleteness with no prior child failure. Validation errors remain 64; resume-equivalence rejection is 78.

#### Scenario: Missing report does not erase a failure
- **WHEN** a child exits 76 without JUnit
- **THEN** the batch returns 76, exposes the missing report and partial totals, and does not replace the child status with 69

#### Scenario: Complete reports with skips
- **WHEN** all selected files are reported, all child exits are zero and reports have skips but no failures or errors
- **THEN** the batch returns 0 with explicit skips; it does not claim that skipped tests passed or that this selection is the full required suite

### Requirement: Equivalent-input resume
`--resume <batch-id>` SHALL verify the original manifest, resolved partition, filters, configuration bytes, stable code fingerprint, tool/runtime identities and effective environment before reusing completed results. It SHALL reuse only complete verified successful groups, create a new attempt for unfinished or failed work and reject mismatched or unverifiable inputs with 78 before launching a group. Previous attempt evidence SHALL remain immutable.

#### Scenario: Resume on unchanged inputs
- **WHEN** one group completed and a later group was interrupted, and current inputs and completed evidence verify equivalent
- **THEN** the completed group is referenced once without rerunning it, remaining work receives new child IDs and totals contain only one chosen attempt per group

#### Scenario: Code configuration environment or evidence differs
- **WHEN** code, config, filters, manifest partition, image identity or effective settings differ, or prior evidence is missing or tampered
- **THEN** reuse is rejected with a precise reason and exit 78; the prior ledger is not overwritten and a fresh non-resume invocation is required

### Requirement: Interruption and abrupt-loss recovery
Controlled cancellation SHALL stop the current runner through existing process cleanup, retain completed groups and record the current and remaining work accurately. After abrupt client loss, batch queries and resume SHALL consult original host-process identity and child-run reconciliation; an alive or unverified detached runner SHALL prevent a new attempt, not be treated as completed or safely gone.

#### Scenario: Controlled interruption
- **WHEN** the batch receives an interrupt during a group
- **THEN** its current child retains existing interruption semantics, later groups are pending, completed evidence survives and the batch returns 130 unless an earlier failure takes precedence

#### Scenario: Killed client and live runner
- **WHEN** the host client is SIGKILLed but an attributed runner remains alive
- **THEN** `m2t batches show <id> --json` exposes incomplete work and the verified child's detached state; resume refuses to start until existing stop/recovery establishes that runner is gone

### Requirement: Separate versioned batch contract
Batch documents SHALL use `schema: "m2t.batch"`, integer `schema_version: 1`, UTC millisecond timestamps, explicit nullable unknown values and child run references. `m2t batches show <id> [--json]` SHALL expose verification time/source and per-group completion. Batch states SHALL NOT extend or reinterpret `m2t.run` v1 states or alter `m2t status` output.

#### Scenario: Existing consumer reads child results
- **WHEN** a batch creates child runs and a consumer reads them through `m2t runs show`
- **THEN** they remain ordinary v1 integration run documents with the existing states, field meanings and three expected artifacts

### Requirement: Private bounded evidence handling
Manifest and batch handling SHALL reject traversal, symlink escape, duplicate or unsafe bundle entries and unbounded parser input; it SHALL never evaluate data. Batch data SHALL be private and metadata SHALL follow existing secret allowlists and runtime-file exclusions. Logs, JUnit and aggregate JUnit SHALL be marked sensitive and not exported automatically.

#### Scenario: Sensitive or malicious input
- **WHEN** a manifest contains shell substitutions, an absolute path, a symlink outside the configured Magento root or a credential-like unsupported field
- **THEN** it is rejected or treated solely as validated data, no command is executed from it, no runtime secret is read and no new secret-bearing metadata is published

### Requirement: Existing behavior remains intact
Without `--manifest`, both commands SHALL retain bounded summaries, complete private logs with native PHPUnit diagnostics, exit precedence, report options, liveness checks, bounded finalization, readiness/snapshot safeguards, cleanup and isolation. With `--manifest`, batch and child returns SHALL be bounded; child logs and batch evidence SHALL remain complete and private. Grouping SHALL NOT alter consumer tests, PHPUnit config, required full CI discovery or suites.

#### Scenario: Existing command and regression suites
- **WHEN** the existing CLI and runner suites, including GraphQL hygiene/empty-selection and registry drain tests, execute after adding batches
- **THEN** their behavioral assertions for preserved selection, exit, evidence, cleanup and discovery remain valid; former live-stream assertions are replaced by bounded-return and log-content checks without weakening other checks

#### Scenario: Multiple child runs emit verbose output
- **WHEN** a manifest executes several groups whose PHPUnit processes emit verbose output
- **THEN** the batch return remains bounded per group and at termination, each child's full output remains in its private log and the batch receipt retains child references and verification

### Requirement: Batch clock failure respects mandatory evidence
Batch creation, verification rendering and finalization SHALL require successful valid UTC clock reads before assigning or publishing timestamps. A clock failure SHALL follow existing mandatory-evidence failure handling, not run-telemetry fail-open success. It SHALL preserve the first nonzero child status and applicable interruption precedence; absent an earlier failure it SHALL return 69. Existing schemas, states and retained evidence SHALL remain unchanged.

#### Scenario: Initial clock or publication read fails
- **WHEN** a required UTC read fails during initial batch creation or publication
- **THEN** the batch exits 69 without launching a child or publishing empty or fabricated verification timestamps

#### Scenario: Final clock read fails after a passing child
- **WHEN** the child exits 0 but a required finish or verification read fails during finalization
- **THEN** the batch exits 69 and does not publish a newly passed terminal root or successful final-attempt record, even if a later clock read recovers

#### Scenario: Final clock failure does not erase prior failure or interruption
- **WHEN** a required UTC read fails during finalization after child exit 76 or an applicable controlled interruption 130
- **THEN** the existing status precedence preserves 76 or 130 respectively, reports unavailable completion evidence and never replaces that status with 0 or 69

### Requirement: Batch queries and renderers guard verification reads
Batch renderers SHALL explicitly obtain a successful valid verification timestamp before emitting JSON, and return failure on unavailable clock evidence. Batch queries SHALL exit 1 on required clock failure, without claiming a fresh verified result using an empty, stale or invented timestamp. Rendering-command success or shell errexit SHALL NOT substitute for checking the clock read.

#### Scenario: Renderer clock failure inside publication
- **WHEN** the UTC verification read fails inside a renderer invoked by batch publication
- **THEN** the renderer fails before emitting JSON and publication propagates the failure through the existing evidence boundary rather than publishing an empty verification timestamp

#### Scenario: Human or JSON query clock failure
- **WHEN** a required UTC verification read fails during a batch query in human-readable or JSON mode
- **THEN** the query exits 1 without a claimed fresh verified result or successful document containing an empty timestamp
