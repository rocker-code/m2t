# Design

## Context

See `proposal.md`. At base `85865ace`, `cmd_exec.sh` labels disposable volumes `m2t.kind=exec`, holds their names only in `M2T_EXEC_VOLUMES`, and `m2t_cli_exit` cleans on EXIT. INT/TERM traps are installed only around the tool, not earlier preparation; HUP is not trapped. A SIGKILL cannot run EXIT. `exec-vendor` keyed volumes are shared caches managed by `gc`; fresh vendor, source and empty volumes are disposable. Docker client termination can leave preparation containers; both running and stopped containers must count as references. No evidence establishes the cause of the reported timeout residue.

## Goals / Non-Goals

**Goals:** Crash-consistent, same-host/same-state-namespace provenance and conservative race-safe bounded recovery for new disposable volumes, with explicit failure diagnostics and preserved exit semantics.

**Non-Goals:** Cleaning old unlabeled/unreceipted volumes, caches, arbitrary Docker daemons, running unknown/stopped containers, or rewriting `gc`/the run registry. No guarantee after SIGKILL until a later exec on the same state namespace and Docker daemon.

## Decisions

1. **Separate disposable ownership from cache identity.** Generate a cryptographically random 128-bit invocation token; derive an opaque namespace from canonical host state directory, and hold a nonblocking exclusive flock on a token-specific lock file from before creating resources through final cleanup. Before creation, persist an atomic minimal receipt under the state directory containing the exact token/namespace and expected disposable names (no project paths, argv or secrets), using restrictive permissions. Creation must reject pre-existing names rather than adopt them; inspect the created volume for exact name, `m2t.kind=exec`, namespace and token labels. Record the name for cleanup immediately after successful creation. The source, fresh vendor and empty volumes use this path; keyed `m2t.kind=exec-vendor` caches never do. Alternatives: prefix alone is not proof; labels alone can be forged or collide and do not bind a state namespace; a PID file is stale after process death.
2. **Fail-closed recovery at the start of a subsequent exec.** Once Docker is reachable, enumerate a fixed maximum number of exact-labeled `m2t.kind=exec` candidates from this namespace, with a bounded per-operation timeout and no global prune. For each candidate, require a valid exact matching local receipt, expected token/name, inspect label/type consistency, minimum age after creation (grace for in-flight writes), nonblocking exclusive token lock, and successful Docker query confirming no running *or stopped* container references the volume. Recheck Docker identity and references under the lock immediately before deletion; if any query errors or candidates exceed budget, preserve and log a short diagnostic. Remove each eligible volume by exact name; keep receipt until all its known volumes are absent and deletion succeeded. Do not rely on `docker volume rm`'s own in-use refusal as the only guard. Alternative: scanning every volume or blocking on another invocation can disrupt concurrent users.
3. **Catch only catchable termination and do not lose results.** Install INT/TERM/HUP signal handling before the first owned resource; arrange EXIT finalization to stop only the exact owned named container, remove exact owned volumes and close lock after bounded Docker attempts. Do not clear resource tracking before confirmed removal; make cleanup idempotent if normal path and EXIT both execute. Preserve the first nonzero tool/preparation status (or 130 on signal) over cleanup failure; a successful command with failed cleanup exits configuration error. Log phase, resource identifier and preservation/removal decision without credential values or argv. Review Bash foreground child/signal behavior and avoid double reporting/indefinite waits; SIGKILL remains uncatchable.
4. **Scope identity to the state namespace.** Existing `m2t_state_dir` supports an overridable XDG state location; a different state root lacks the local receipt and must preserve the foreign volume. Multiple worktrees using the same root share the per-token lock, with no worktree path exposed in labels. A process using a different daemon cannot recover this daemon's resources. Docker metadata/receipts are operational evidence among cooperative local invocations, not protection against a hostile user with Docker daemon access.

## Risks / Trade-offs

- Receipt creation or interruption in the create/receipt window → persist receipt before create; keep unmatched receipts harmless and report an ambiguous volume rather than delete it.
- Labels/receipt collision or Docker idempotent `volume create` → reject existing names, verify metadata after create and before delete, never adopt/delete a mismatched resource.
- `docker ps` query failure confused with empty result → capture exit code explicitly and fail closed; include stopped containers.
- Docker daemon hangs or very large volume population → bounded candidate scan and timeout; report incomplete sweep and leave resources intact. Do not block the user tool indefinitely or claim all orphans recovered.
- Tool killed while preparation container runs → volume remains referenced and preserved; later retry may recover after container exits. Do not force-remove a non-owned container by prefix.
- Shared vendor cache inadvertently swept → exact `m2t.kind=exec` plus receipt; retain current `gc` cache locking policy.

## Migration Plan

New executions create receipts/labels; legacy `m2t.kind=exec` volumes remain untouched. On rollback new volumes are no longer automatically reclaimed; no migration of Docker data or caches. Describe manual diagnosis for legacy residues without automated deletion.
