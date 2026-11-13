# Proposal

## Why

`m2t exec` tracks disposable Docker volumes only in shell variables; a hard kill or external timeout can strand them, and the next run has no safe way to distinguish them from active or legacy resources. The reported timeout and observed volumes do not establish causation, so recovery must rely on verifiable resource provenance rather than that incident.

## What Changes

- Mark new per-invocation disposable exec volumes and the tool container with a bounded identity; track candidates separately from verified-owned resources, and coordinate their lifecycle with a per-invocation lock. Never adopt a resource simply because its name was selected or Docker returned it from a create call.
- Reconcile only eligible, proven-owned, unused and unlocked disposable resources on a subsequent `exec`; preserve ambiguous, active and legacy volumes with actionable diagnostics.
- Make signal/normal cleanup best-effort, bounded, identity-verified before **every** removal (including EXIT), and faithful to the original tool or interruption status; report failures accurately.
- Extend focused CLI/Docker tests and document recovery behavior without exposing credentials or changing vendor-cache retention.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `container-php-execution`: recovery, safe ownership and concurrent-use invariants for disposable exec volumes, plus cleanup/status observability.

## Impact

`skills/m2t-integration-tests/scripts/lib/cmd_exec.sh`, `cli.sh`, existing lock/state helpers, `tests/cli/exec.bats`, `tests/live/exec.sh`, CLI help/README/agent skill. Docker labels/volume inspection and host flock; no public API or changed cache key. No `docker volume prune`, shared cache deletion, or `gc` rewrite. #37 may consume diagnostic semantics later but is not a prerequisite.
