# Proposal

## Why

[Issue #67](https://github.com/rocker-code/m2t/issues/67): m2t already explains how to avoid repeated private-log reads, but an agent waiting for quiet work can still repeatedly query progress or restart a run on automatic reactivation. The guidance needs to say both how to wait and when a fresh observation is useful.

## What Changes

- Explain how to use native completion or do independent work while a known execution is healthy, keeping the same execution ID and next expected event across automatic reactivations.
- Describe a supported bounded wait when no completion notification is available, and what to report when the executor cannot wait. Avoid polling, count-only progress messages, and duplicate launches.
- Reserve point-in-time diagnosis for explicit status requests, unknown results on reactivation, failure, or concrete signs of a stall. Reconcile terminal result, original exit code, and applicable integrity before claiming success.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `agent-test-guidance`: define agent waiting and resumption, and align the cold-start recovery scenario with that guidance.

## Impact

- `skills/m2t-integration-tests/SKILL.md` and `docs/wiki/Agentes.md` carry the agent-facing instructions; `docs/wiki/Historico-de-execucoes.md` clarifies when to use the existing history commands.
- The M2T CLI, OpenCode, and private-log policy are outside this change. Validation uses existing documentation checks and controlled agent/executor traces.
