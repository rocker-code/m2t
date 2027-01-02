# execution-log-reader Specification

## Purpose

Let an operator inspect a bounded excerpt or follow one private M2T execution log independently of the process that writes it.

## Requirements

### Requirement: Bounded local reads
`m2t logs [<id>] [--tail N]` SHALL return the last N lines of the selected `output.log` at the initial read boundary and exit without waiting. N defaults to 100 and MUST be a nonnegative decimal integer. Only original log bytes SHALL reach stdout. Stderr SHALL identify the ID, execution type and absolute log path, plus the selected worktree for automatic selection.

#### Scenario: Four producers
- **WHEN** the caller supplies a `test`, `graphql`, `unit` or `exec` ID with `--tail 2`
- **THEN** the reader returns at most the last two lines from that execution, preserving timestamps, encoding and any unterminated final line

#### Scenario: Empty, growing or finished
- **WHEN** the log is empty, `--tail 0` is requested, or the producer is still appending or has failed
- **THEN** a successful read exits zero, with empty stdout for zero lines or an empty file, without requiring final checksums, interpreting the test result or chasing later writes

### Requirement: Worktree selection and history
Without an ID, the reader SHALL choose the latest reliable start among `test`, `graphql`, `unit`, `static`, `rest`, `soap`, `functional` and `exec` in the canonical current or globally selected `--worktree` root. A validated ID SHALL select exactly one execution independently of the caller's directory. The reader MUST reject a known conflict with an explicit worktree.

#### Scenario: Interleaved worktrees
- **WHEN** two worktrees have overlapping executions and an older log was modified most recently
- **THEN** each selection returns only its own latest start, including work in progress, with a deterministic ID tie-break for equal starts
- **AND** neither batch dependency preparation nor unassociated history competes for selection

#### Scenario: Legacy receipt
- **WHEN** a private execution lacks historical worktree metadata
- **THEN** it remains readable by valid ID without inferring a worktree from the caller, log contents or directory timestamps

#### Scenario: No match or conflict
- **WHEN** selection is ambiguous, no execution qualifies, or an explicit worktree conflicts with the recorded root
- **THEN** the reader fails with a short diagnostic and no log bytes or fallback to another worktree

#### Scenario: SOAP diagnostics
- **WHEN** a SOAP execution has started preparation or completed disposal
- **THEN** its associated private log is selectable offline by `soap-…` execution ID and by latest reliable start in its own worktree, without creating a run history entry

#### Scenario: Functional diagnostics
- **WHEN** a Functional execution has started preparation or completed disposal
- **THEN** its private log is selectable offline by `functional-…` execution ID and by latest reliable start in its own worktree, without creating a run history entry

### Requirement: Early private association
Project-bound `unit` and `exec` SHALL publish only the private metadata needed to associate an execution with its resolved worktree and start before running preparation or the program. They SHALL preserve existing capture, final receipts, status and isolation from `m2t.run` history.

#### Scenario: Execution still preparing
- **WHEN** the project is resolved and preparation starts before a final receipt exists
- **THEN** the execution is selectable by its worktree and original start without storing argv, credentials or environment contents

#### Scenario: Association unavailable
- **WHEN** an independent PHP version preflight skips project discovery, project selection fails, or reliable start or association metadata is unavailable
- **THEN** any accessible private log remains available by ID only, without forcing discovery, inventing metadata or changing the functional result

### Requirement: Private read-only access
The reader SHALL use only the user's private host evidence for the selected ID. It MUST NOT follow unsafe links, accept arbitrary paths, create files, reconcile state, take exclusive execution locks, require Docker, Composer or authentication, prepare environments or modify evidence. Errors SHALL produce a short English diagnostic and nonzero status without exposing unrelated data.

#### Scenario: Offline read
- **WHEN** a provisional run is read without services or credentials
- **THEN** its partial log is readable without updating its record, manifest, locks or lifecycle

#### Scenario: Invalid argument or unsafe target
- **WHEN** an ID is unknown or malformed, options are invalid, or the selected metadata or log is unsafe, inconsistent or inaccessible
- **THEN** the reader rejects the request without opening an alternate log, emitting unrelated bytes or creating a missing file
- **AND** an absent log for the newest selected execution never causes substitution of an older execution

### Requirement: Explicit follow of one file
Only `-f` or `--follow` SHALL continue after the initial excerpt, forwarding newly appended bytes from the same file until interrupted or a read failure occurs. The reader SHALL remain independent of producer completion, signals and cleanup.

#### Scenario: New writes and interruption
- **WHEN** an operator starts follow on an empty or populated log and another execution starts
- **THEN** the reader emits the requested initial lines and subsequent writes exactly once, with only new bytes for `--tail 0`, and never switches executions
- **AND** Ctrl+C exits the reader with status 130 while a live producer can continue writing undisturbed

#### Scenario: Interruption immediately after an append
- **WHEN** the reader receives SIGINT while rechecking a valid target immediately after forwarding appended bytes
- **THEN** the reader exits promptly with status 130, without further stdout or stderr output

#### Scenario: Lost target
- **WHEN** the selected file disappears, is replaced, becomes inaccessible or is detectably truncated while following
- **THEN** the reader terminates promptly with a short diagnostic and nonzero status without waiting for recovery or reading a replacement
