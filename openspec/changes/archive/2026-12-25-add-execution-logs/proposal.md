# Proposal

## Why

[Issue #55](https://github.com/rocker-code/m2t/issues/55) asks for a way to inspect one private execution log without knowing which store holds it. Operators need to see progress in a separate terminal while agents keep routine diagnosis bounded and avoid exposing sensitive output.

## What Changes

- Add `m2t [--worktree <path>] logs [<id>] [--tail N] [-f|--follow]`. Return the last 100 lines by default. Select once by ID or by latest start in the selected worktree across `test`, `graphql`, `unit` and `exec`.
- Publish minimal private selection metadata for project-bound `unit` and `exec` before preparation. Preserve existing logs, receipts and `m2t.run` v1. Keep unassociated history accessible by validated ID.
- Allow explicit follow only through this separate reader. The 2026-11-27 decision supersedes only #46's prohibition on a separate streaming command. Execution summaries, failure handling, report flags and privacy guarantees stay intact.
- Highlight the operator/agent distinction in help, documentation and the distributed skill. Agents use summaries first, inspect limited failure excerpts as needed and never start continuous reading without an explicit user request to do so.

## Capabilities

### New Capabilities

- `execution-log-reader`: private local selection, bounded output and interruption-safe follow of one `output.log`.

### Modified Capabilities

- `execution-output-policy`: scope the streaming exception to the independent reader.
- `agent-test-guidance`: specify the authorization boundary, examples and limits for diagnosis.

## Impact

Host CLI, private capture metadata, packaged reader, help, skill, command reference, Bats and installer fixtures. No changes to Docker workloads, execution defaults, run queries, retention, export or batch aggregation. No publication or consumer automation changes.
