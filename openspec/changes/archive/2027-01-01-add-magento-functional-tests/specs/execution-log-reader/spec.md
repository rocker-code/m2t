# Spec Delta

## MODIFIED Requirements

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
