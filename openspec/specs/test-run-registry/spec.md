# test-run-registry Specification

## Purpose
Keeps a durable, verifiable record of every M2T integration and GraphQL test execution, so people and workflow tools can query which code ran, what state it reached and which evidence survives, without inferring it from containers.

## Requirements

### Requirement: Per-execution run record
Every `m2t test` and `m2t graphql` invocation that passes argument and worktree validation SHALL receive a unique run ID before any service, image or vendor preparation, and SHALL persist its record in a run directory under the M2T host state directory, outside every worktree and Docker volume. The CLI SHALL announce the run ID on stderr before preparation.

#### Scenario: Passing and failing runs are distinct
- **WHEN** an operator runs one passing and one failing integration test in the same worktree
- **THEN** two run records exist with different run IDs, kinds `integration`, states `passed` and `failed`, and exit codes `0` and `1`

#### Scenario: Invalid arguments
- **WHEN** a command fails host-side argument validation (exit 64) or is outside a Magento worktree (exit 65)
- **THEN** no run record is created and the exit code is unchanged

#### Scenario: Selection rejected inside the runner
- **WHEN** a test path passes host validation but matches nothing inside the runner (exit 64)
- **THEN** the run record is `failed` with exit code 64 and no test result

#### Scenario: Run ID available before preparation
- **WHEN** a run starts
- **THEN** stderr contains `m2t: run <run-id>` before any image, vendor or service message, and the record already exists in state `preparing`

### Requirement: Artifacts captured independently of report options
Each run directory SHALL capture the combined CLI output log, the phase timings and the JUnit report produced by PHPUnit, whether or not `--junit` or `--timings` were given. Explicit `--junit`/`--timings` paths SHALL keep receiving their reports with their current content and failure behavior.

#### Scenario: No report options
- **WHEN** `m2t test <path>` or `m2t graphql <path>` runs in an initialized project without `--junit` or `--timings` and PHPUnit produces a report
- **THEN** the run directory contains the output log, timings and JUnit report, and the record lists them as present

#### Scenario: With report options
- **WHEN** the operator passes `--junit <host-path>` and `--timings <host-path>`
- **THEN** those paths receive the same reports as before this change and the run directory also holds its own copies

#### Scenario: Old report after early integration failure
- **WHEN** a new integration run fails during prerequisite, preparation or service startup with an old container-side report still present
- **THEN** the new record marks JUnit absent/unverified with no counts, never copies the prior report and preserves the actual exit code

#### Scenario: Old report after early GraphQL failure
- **WHEN** a new GraphQL run fails before or during `prepare` with an old container-side report still present
- **THEN** the new record marks JUnit absent/unverified with no counts, never attributes the prior report to the run and preserves the actual exit code

#### Scenario: GraphQL preparation and test share timings
- **WHEN** a GraphQL run executes both `prepare` and `test` after an earlier run left JUnit and `graphql-timings.tsv` in the runner
- **THEN** this run clears both old files before preparation, preserves its preparation timings on entry to `test`, appends test and hygiene timings, clears only JUnit again before PHPUnit, and captures no prior run's JUnit or timing rows

#### Scenario: GraphQL test validation fails before PHPUnit
- **WHEN** GraphQL test argument or READY validation fails before PHPUnit
- **THEN** the registry records the original failure with no JUnit counts from an earlier invocation; verified preparation timings from this run may remain partial

### Requirement: Code identity of the tested working tree
The record SHALL identify the tested repository (credential-free), worktree, HEAD and branch. Its fingerprint SHALL include staged changes, tracked edits, deletions, renames, symlinks and untracked non-ignored content in the snapshot scope. Identity SHALL be `clean`, `dirty`, `ambiguous` or `unavailable`; an unavailable identity SHALL NOT be presented as exact proof or fail the test command.

#### Scenario: Uncommitted change on the same HEAD
- **WHEN** two runs use the same HEAD but a tracked or untracked file differs between them
- **THEN** both records show the same HEAD, `dirty` identity for the modified tree and different fingerprints

#### Scenario: Clean tree reproducibility
- **WHEN** two runs use the same HEAD with no local changes
- **THEN** both records show identity `clean` and the same fingerprint, and `m2t runs fingerprint` on that worktree prints the same fingerprint

#### Scenario: No git metadata
- **WHEN** the worktree is not a git repository or git is not installed on the host
- **THEN** the run proceeds unchanged and the record shows identity `unavailable` with a reason

#### Scenario: Worktree is not written
- **WHEN** the code identity is captured
- **THEN** no file in the worktree, including the git index, is created or modified

#### Scenario: Staged change and unusual path
- **WHEN** a staged-only change or a change in a path containing whitespace or a newline is present
- **THEN** the fingerprint changes without splitting or losing the path and no Git object is written

#### Scenario: Ignored file copied into the snapshot
- **WHEN** an ignored file outside the sync exclusions is present
- **THEN** the identity is `unavailable` with a generic reason that does not disclose the ignored file name or contents

#### Scenario: Newly created declared report in the worktree
- **WHEN** a declared `--timings` or `--junit` destination was absent at invocation start and the run creates it inside the worktree
- **THEN** the exact output file alone is excluded consistently from the run's before/after fingerprints; writing it does not make the code identity `ambiguous`, and `m2t runs fingerprint --run <id>` can compare the same scope

#### Scenario: Existing report path is a code input
- **WHEN** a declared destination was already tracked, staged or non-ignored untracked at invocation start, or resolves through a symlink to a fingerprintable source input
- **THEN** it is not excluded; a monitored content change is detected as `ambiguous` and no parent directory or neighboring code path is omitted

#### Scenario: Existing ignored report path copied into snapshot
- **WHEN** a declared destination already exists as an ignored-but-copied file and its content changes during the run
- **THEN** it is not excluded, identity remains conservatively `unavailable` with no claim to hash or detect its content, and no neighboring code path is omitted

### Requirement: Concurrent change detection
The fingerprint SHALL be captured before the worktree snapshot is taken, after it completes and after test execution. When captures differ or a capture finds the HEAD/index changing mid-read, the record SHALL mark the identity `ambiguous` with available fingerprints; the tested code SHALL NOT be reported as either version. This comparison does not promise detection of a transient edit reverted between captures; consumers must use an otherwise stable checkout for definitive evidence.

#### Scenario: File edited during snapshot
- **WHEN** the working tree changes between the pre-snapshot and post-snapshot captures
- **THEN** the record shows identity `ambiguous` with both fingerprints and the run's exit code is unaffected

#### Scenario: File edited after snapshot while tests execute
- **WHEN** the working tree changes between the post-snapshot capture and the end of execution
- **THEN** the record shows identity `ambiguous` without changing the test exit code

### Requirement: Delivered snapshot boundary preserved
Code identity SHALL use the initialized project's actual scope-specific snapshot exclusions at the configured Magento root, never reading excluded host runtime secrets or treating templates and other copied inputs as runtime exclusions.

#### Scenario: Only an excluded runtime file changes
- **WHEN** a file excluded by the selected snapshot scope changes or is unreadable
- **THEN** identity capture does not read it, its content does not affect the fingerprint and it does not by itself make identity unavailable

#### Scenario: Versioned template changes
- **WHEN** a copied template such as `env.php.template`, a `.dist` file, project configuration or `app/etc/config.php` changes
- **THEN** its change affects code identity rather than being hidden by the runtime exclusion policy

### Requirement: Verified run state
Each record SHALL expose exactly one state: `preparing`, `running`, `detached`, `passed`, `failed`, `interrupted` or `incomplete`. `preparing`/`running` SHALL require the run's live lock holder and its original CLI process; containers, stale lock files, reused PIDs or report files alone SHALL NOT prove activity or success.

#### Scenario: Active run
- **WHEN** a run's CLI process tree is alive in preparation or PHPUnit execution
- **THEN** a query reports `preparing` or `running` with verification source `host-process`

#### Scenario: Runner invocation is not PHPUnit liveness
- **WHEN** a verified runner invocation is preparing integration configuration or performing GraphQL post-test hygiene
- **THEN** `running` or `detached` describes that invocation with its last observed phase, not a claim that PHPUnit is still executing

#### Scenario: Finished run is no longer announced as active
- **WHEN** a run's CLI has exited normally or by error
- **THEN** every later query reports its terminal state with verification source `final-record`, even when the instance containers are still running

#### Scenario: Reused PID or stale lock file
- **WHEN** the recorded host PID now belongs to another process or a lock file from an old run exists
- **THEN** the run is not reported as active on that basis

### Requirement: Reconciliation after abrupt loss
A query SHALL reconcile a run whose original CLI is gone. Only a correctly attributed live runner SHALL yield `detached`; an orphan lock holder alone SHALL yield provisional `incomplete` with its source and unknown result. `incomplete` SHALL remain re-verifiable (`terminal: false`); only an observed CLI exit can finalize a result.

#### Scenario: CLI killed while the runner continues
- **WHEN** the host CLI is killed with SIGKILL while PHPUnit keeps running in the runner
- **THEN** a query reports `detached` with `verification.runner: alive` only after proving the matching runner ID, session ID and process start identity, and reports no test result

#### Scenario: Orphaned tee without a runner
- **WHEN** the original CLI is gone and an orphaned tee or Compose child still holds its run lock but no matching runner session is proven alive
- **THEN** the state is provisional `incomplete` with source `orphaned-client`, runner `gone` or `unverified`, null exit code and no claim that PHPUnit is active

#### Scenario: CLI and runner both gone
- **WHEN** the host CLI was killed and no runner session with that run ID is alive
- **THEN** a query reports `incomplete`, exit code `null`, missing reports marked absent, and the verification source and time of the reconciliation

#### Scenario: Runner cannot be inspected
- **WHEN** the CLI process tree is gone and Docker or the runner container is unavailable
- **THEN** the state is `incomplete`, `terminal` is false and the verification records that the runner was not verified; a later query can observe that same runner still alive and report `detached`

#### Scenario: Runner session PID reused
- **WHEN** a stale session marker names a PID now held by a different process
- **THEN** the run is not reported as an active runner session

### Requirement: Truthful terminal result
On every exit path the CLI SHALL finalize its record with the original functional exit code and the phase reached, SHALL map exit 0 to `passed`, 130 to `interrupted` and any other functional code to `failed`, and SHALL record every expected artifact as present (with size and SHA-256) or absent (with reason). Registry failures SHALL be reported without inventing a complete available log or valid success evidence, while preserving an earlier functional nonzero code.

#### Scenario: Preparation failure
- **WHEN** service readiness fails with exit 69
- **THEN** the record is `failed` with exit code 69, phase `services`, the output log present if capture succeeded and JUnit absent with reason `not produced`

#### Scenario: Ctrl-C
- **WHEN** the operator interrupts a run during preparation or PHPUnit
- **THEN** the command exits 130, the record is `interrupted`, and any reports the runner already produced for this run are captured and marked partial

#### Scenario: PHPUnit failure with report
- **WHEN** PHPUnit fails tests and writes JUnit
- **THEN** the record is `failed` with exit code 1 and JUnit counts for tests, assertions, failures, errors and skipped

#### Scenario: GraphQL pass followed by failed restoration
- **WHEN** PHPUnit produced a passing JUnit but GraphQL baseline restore fails with 69
- **THEN** the record is `failed` with exit code 69, retains passing JUnit counts as test evidence only, preserves data hygiene diagnostics in its log and leaves the sandbox's DIRTY quarantine unchanged

#### Scenario: GraphQL assertion and restoration both fail
- **WHEN** PHPUnit exits 1 and subsequent GraphQL hygiene fails with 69
- **THEN** the record remains `failed` with exit code 1, preserves the distinct hygiene failure in its log and never replaces the earlier failure with a reporting or cleanup status

#### Scenario: Empty or skipped-only GraphQL selection
- **WHEN** PHPUnit returns zero but the GraphQL discovery guard rejects zero executable tests
- **THEN** the run is `failed` with exit code 64, never `passed` from the JUnit or per-test events, and hygiene and available report capture retain their existing behavior

#### Scenario: Registry I/O fails
- **WHEN** registry directory creation, lock acquisition, log-file write, JSON or checksum write fails while the command runs under `set -euo pipefail`
- **THEN** the error names evidence availability and never claims an accessible complete log or verified pass; an earlier nonzero functional result remains authoritative, partial evidence is recorded when possible and an unqueryable run ID is not announced

### Requirement: Run query interface
`m2t runs` SHALL list runs newest first and `m2t runs show <run-id>` SHALL describe one run, both in human-readable form by default and as `m2t.run` JSON with `--json`. Every answer SHALL include when and how the state was verified. An unknown run ID SHALL exit 64.

#### Scenario: Human and structured query
- **WHEN** an operator runs `m2t runs` and `m2t runs show <id> --json`
- **THEN** the table shows run ID, kind, state, exit code, start, duration, code identity and worktree, and the JSON validates as `m2t.run` version 1

#### Scenario: Filter by correlation tag
- **WHEN** runs were started with `--tag workflow_run=wf-1` and others without it
- **THEN** `m2t runs --tag workflow_run=wf-1 --json` lists only the tagged runs

### Requirement: Versioned structured contract
Run documents SHALL carry `schema: "m2t.run"` and integer `schema_version: 1`. Version 1 MAY add fields, but removing/renaming fields, changing their types/meaning or adding states SHALL increment the version. Timestamps SHALL be RFC 3339 UTC with millisecond precision. `terminal` SHALL be true only for CLI-observed `passed`, `failed`, `interrupted`; expected artifacts SHALL have typed entries and explicit presence.

#### Scenario: Consumer reads version 1
- **WHEN** a consumer parses a run document
- **THEN** it finds run ID, kind, state, terminal flag, phase, exit code, timestamps, verification, code identity, selection, environment, tags, counts and artifact references with the types defined for version 1

#### Scenario: Additive extension
- **WHEN** a later M2T release adds a field to version 1
- **THEN** documents keep every version 1 field and consumers ignoring unknown fields still read them

#### Scenario: Unknown result is not terminal
- **WHEN** a run is provisionally `incomplete`
- **THEN** its exit code and finish time are null, `terminal` is false, and expected artifacts report present, absent or excluded with stable field types

### Requirement: Optional workflow correlation
`m2t test` and `m2t graphql` SHALL accept repeatable `--tag <key>=<value>` options recorded verbatim as tags. Keys SHALL be restricted to `workflow_run`, `issue`, `stage`; values SHALL be validated against a restricted safe character set and length. Unknown/duplicate keys or invalid values SHALL exit 64 before a run is created. Tags SHALL NOT affect test selection or execution.

#### Scenario: Workflow correlation
- **WHEN** a workflow passes `--tag workflow_run=wf-20261104T032324Z-db9acc02 --tag issue=12 --tag stage=apply`
- **THEN** the record holds those three tags and its own distinct M2T run ID

#### Scenario: Unsafe tag
- **WHEN** a tag value contains whitespace, quotes or control characters
- **THEN** the command exits 64 and no run record is created

### Requirement: Sensitive data handling
Run records SHALL NOT contain credentials, Composer auth contents or paths, environment values outside a documented non-secret allowlist, remote URL user information, raw arbitrary PHPUnit arguments, sensitive selection values or runtime-secret file names. Run directories and files SHALL be private to the host user. Output logs and JUnit content SHALL be flagged sensitive because they are not redacted; the run document itself is private local metadata and SHALL be reviewed before sharing.

#### Scenario: Credentials during vendor build
- **WHEN** a run builds the vendor cache using `$HOME/.composer/auth.json`
- **THEN** neither credential values nor the fixed credential file path appears in `run.json`

#### Scenario: Remote with embedded token
- **WHEN** the origin remote URL contains user information
- **THEN** the record's repository URL omits it

#### Scenario: Directory permissions
- **WHEN** a run directory is created
- **THEN** it is accessible only by the owning user

### Requirement: Portable export and integrity verification
`m2t runs export <run-id> <dest-dir>` SHALL write a private portable directory with sanitized metadata, relative artifact names and `SHA256SUMS` covering the exact exported `run.json` and included artifacts. Logs and JUnit SHALL be excluded by default; opt-in flags SHALL warn that they need review. `m2t runs verify <run-id|dir>` SHALL check metadata and included artifact hashes (0 intact, 1 missing/mismatch). Checksums SHALL NOT be presented as authenticity or proof of test sufficiency.

#### Scenario: Verify from another directory
- **WHEN** an exported run is moved to another directory or host and verified there
- **THEN** verification succeeds without access to the original run directory or worktree

#### Scenario: Tampered or missing artifact
- **WHEN** an exported artifact's content changes or a file declared present is missing
- **THEN** verify exits 1 and names the artifact

#### Scenario: Tampered metadata
- **WHEN** `run.json` is changed or removed without changing its `SHA256SUMS` entry, in either the local record or a portable export
- **THEN** `runs verify` exits 1 and names `run.json` before trusting its contents

#### Scenario: Rewritten manifest is not authentication
- **WHEN** a consumer receives a bundle whose files and `SHA256SUMS` could both have been replaced
- **THEN** a matching checksum proves only consistency of those bytes, not their trusted origin or that tests passed; the consumer checks provenance and required gates separately

#### Scenario: Logs excluded by default
- **WHEN** export runs without `--include-logs`
- **THEN** the export marks the output log as `excluded` and contains no log file

#### Scenario: JUnit excluded by default
- **WHEN** export runs without `--include-reports`
- **THEN** the export marks JUnit as `excluded`; opting in warns that the unredacted report needs review before sharing

#### Scenario: Portable private metadata
- **WHEN** a run is exported into a new or pre-existing empty destination
- **THEN** destination permissions are private, symlink traversal is rejected, local-only absolute paths become null with stable v1 types, and excluded artifacts are marked explicitly

### Requirement: History retention independent of instances
Run records and their artifacts SHALL survive `m2t down`, `m2t reset` (both scopes) and `m2t gc` instance removal. Records SHALL be deleted only by `m2t gc --runs-older-than <duration>`, which removes terminal records finished before that age and never removes a non-terminal or detached run.

#### Scenario: Instance removed after a run
- **WHEN** a run finishes and its instance is removed with `m2t down`
- **THEN** `m2t runs show <id>` still returns the record and its captured artifacts

#### Scenario: Explicit pruning
- **WHEN** `m2t gc --runs-older-than 30d` runs while one old terminal run and one active run exist
- **THEN** only the old terminal run is removed and the count is reported

### Requirement: Existing CLI contracts preserved
The registry SHALL preserve functional exit-code precedence, instance isolation, locking, `m2t status` output and current `--junit`/`--timings` behavior. It SHALL capture native PHPUnit output and stage diagnostics in the private host log instead of forwarding them; the human result SHALL follow the bounded execution-output policy. It SHALL NOT silently alter the `m2t.run` v1 schema, `runs` query output or export privacy.

#### Scenario: Live output unchanged
- **WHEN** a test run prints PHPUnit progress
- **THEN** it appears in the host log rather than the terminal or CI default return while the bounded summary reflects the verified result

#### Scenario: Stage finalization and progress fail-open
- **WHEN** a run fails through bare shell exit, is interrupted, or cannot activate the PHPUnit progress payload
- **THEN** existing owned stage failure lines, original diagnostics and fail-open warning remain in the host log without duplicate finalization, and registry cleanup preserves the original status

#### Scenario: Readiness or snapshot failure before runner work
- **WHEN** service readiness fails or snapshot synchronization rejects unreadable input
- **THEN** existing recovery limits, status 69 or 78, isolation and no-early-report-export behavior are unchanged; the new host registry records the failed attempt without reading a previous runner report or updating the legacy last-run marker

#### Scenario: Advisory stage signal is not run proof
- **WHEN** a missing, stale or invalid runner progress-stage token is observed
- **THEN** the registry does not use it to prove activity, success or report ownership, and the existing generic failure-summary fallback remains unchanged

#### Scenario: Existing suites
- **WHEN** the existing CLI, timings, status, lock and GraphQL command suites run
- **THEN** they pass after output expectations are updated to the bounded contract without weakening report or status assertions

### Requirement: Correct millisecond registry clock evidence
Registry UTC timestamps and epoch-derived durations SHALL preserve fractional leading zeros and consistently truncate sub-millisecond digits. Published run and inherited batch timestamps SHALL retain their existing UTC millisecond format. Run and batch v1 fields, states, fingerprint inputs and liveness proofs SHALL remain unchanged; a timestamp or duration SHALL NOT prove activity or success.

#### Scenario: Leading-zero UTC fraction
- **WHEN** a registry or batch timestamp observes epoch 1794168367.070999999
- **THEN** the published value is `2026-11-08T20:06:07.070Z`, not `.700Z`, with its existing field type and schema version

#### Scenario: Numeric registry interval
- **WHEN** an existing run-duration or fingerprint-capture interval observes 1794168367.070 then 1794168367.426
- **THEN** the interval is 356 integer milliseconds and identity/state decisions do not change

### Requirement: Registry clock failure preserves evidence boundaries
A genuinely backwards registry duration SHALL retain its signed integer delta, never zero or an absolute value. An unreadable or malformed clock during run telemetry SHALL use existing failure handling without fabricated timestamps or numeric fields. Telemetry failure SHALL warn without raw clock output and SHALL NOT change the underlying single-run functional status, streams, cleanup or liveness evidence. Query failures SHALL NOT be treated as successful telemetry reads.

#### Scenario: Backwards registry duration
- **WHEN** an epoch-derived registry interval observes 1794168367.426 then 1794168367.070
- **THEN** the delta is -356 milliseconds, not a valid performance sample, while the witnessed functional result remains distinct

#### Scenario: Unreadable clock during publication
- **WHEN** a required clock read fails or is malformed during registry initialization, update or finalization
- **THEN** that operation follows existing warn-and-unavailable behavior rather than publishing an empty or invented timestamp, invalid JSON or a fabricated duration, and the original command result remains authoritative

#### Scenario: Existing consumers
- **WHEN** valid-clock run and batch documents and their artifacts are queried, exported, verified or reused by existing consumers
- **THEN** v1 validation, integrity, equivalent-input checks, process identity and artifact attribution remain compatible without migrating old records

### Requirement: Queries require a successful verification clock read
Run queries SHALL obtain a successful valid UTC verification timestamp before rendering its field or verified summary. Failed or malformed reads SHALL cause explicit query failure with exit 1, never a successful empty, stale or invented verification timestamp. Failure of a clock substitution inside a rendering command SHALL NOT be inferred from that command's status or shell errexit.

#### Scenario: JSON list verification clock fails
- **WHEN** the UTC reader fails while a run list is requested as JSON
- **THEN** the query exits 1 without emitting an empty or fabricated verification field, rather than returning an exit-0 run-list document

#### Scenario: Human show verification clock fails
- **WHEN** a required verification clock read fails for a human-readable run query
- **THEN** the query exits 1 without claiming a fresh verified summary from an empty or stale timestamp, and the original run evidence is not rewritten as success

### Requirement: Configured selection evidence
New test and GraphQL records SHALL retain the `m2t.run` v1 selection fields, use null for an absent adapter and identify the resolved safe configuration. Existing records and exports SHALL remain readable without reinitializing their worktrees. The manifest contents, template key and connection credentials MUST NOT appear in metadata.

#### Scenario: GraphQL selection without adapter
- **WHEN** a run starts using a configured functional XML
- **THEN** `runs show --json` identifies the selected XML and reports `selection.adapter` as null, and verification and export preserve the original run attribution
