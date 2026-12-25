# Proposal

## Why

[Issue #57](https://github.com/rocker-code/m2t/issues/57) needs a safe way to finish cleanup after the delivery queue has advanced. A leftover one-shot container can hold scratch resources, and a dedicated idle search service can hold memory, while the next task may already be using the same checkout.

## What Changes

- Add `m2t [--worktree <root>] gc selected` with repeatable `--remove-exec <exec-id>` and `--stop-search <run-id>`, one of `--dry-run` or `--yes`, and optional `--json`. Recheck each exact target under lock. Report actions, safe repeats, preservation reasons and failures independently.
- Use the existing public execution IDs. Retain private proof for project-bound disposable `exec-tool` helpers. Normal auto-removal continues; only verified inactive leftovers qualify.
- Allow an explicit graceful stop of the dedicated OpenSearch Minimum container from the latest eligible integration test. Prevent stale requests from stopping a reused service. The next compatible `m2t test` resumes the same container and data through normal readiness.
- Teach the distributed skill to hand off a fixed selection after confirmed delivery, advance the queue independently and record the worker's result for retry.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `test-job-lifecycle`: selective preview, confirmation, locked execution and per-target outcomes.
- `container-php-execution`: durable attribution and bounded removal of inactive project helpers.
- `sandbox-search-runtime`: idle integration search stop and verified on-demand restart.
- `agent-test-guidance`: asynchronous closeout using the public CLI and summaries.

## Impact

Host CLI, private execution and environment metadata, lifecycle and search checks, packaged skill, command help, Wiki and CLI/live tests. No change to existing `gc`, `gc --idle`, `down`, `reset`, volume recovery, public run schema or execution summaries. No pruning, checkout management, scheduler, image change or dependency on #56. Shared services, GraphQL jobs, E2E, persistent PHP runners, databases, volumes, dependency caches and historical evidence stay outside the action set.
