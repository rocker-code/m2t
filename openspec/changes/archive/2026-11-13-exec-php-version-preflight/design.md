# Design

## Context

See `proposal.md`. At merged base `c96800f732c42de64c52cd17e39443c393654f53` (#37 at `b1ca710`, #36 at `c96800f`), `m2t_cmd_exec` resolves the Composer project and hashes manifests before Docker, then calls `m2t_exec_identity_start` for bounded orphan reconciliation and an invocation-specific receipt/lock/token, builds the image, copies a full sanitized source volume, possibly builds vendor and runs the tool. The tool uses a labeled `docker run --rm --cidfile` with verified ID cleanup; `cli.sh` EXIT invokes that cleanup only when a receipt and lock exist. #37 also supplied `M2T_WORKTREE_GIVEN=1` on *both* global selector syntaxes, but exec still needs to distinguish `--composer-dir` presence. The live `container-php-execution` spec now includes #36 recovery/finalization guarantees; this delta makes one explicit project-selection exception without weakening them. CLI `tests/cli/exec.bats` and real-Docker `tests/live/exec.sh` exercise the full path and recovery. Existing `m2t_stage_start/end` logs elapsed stages. No comparable timed baseline was supplied; the issue's >120-second report is unverified and cannot identify the slow phase.

## Goals / Non-Goals

**Goals:** One auditable and isolated fast route for the exact `php -v` command, with a small preservation matrix and comparable cold/warm measurement.

**Non-Goals:** General command classification, shortcuts for Composer/GrumPHP/PHPUnit, vendor-cache changes, arbitrary PHP arguments, Magento setup optimization, fixed latency guarantee.

## Decisions

1. **Dispatch before project resolution and manifest access.** Gate on argv count 2 and exact bytes `php` and `-v`, *absence of both selectors* `--worktree` and `--composer-dir` (not emptiness of their stored values), and false `--write`, `--git`, `--require-coverage-driver`. Reuse the already-existing `M2T_WORKTREE_GIVEN` flag from `cli.sh`; track `--composer-dir` presence in `cmd_exec.sh` for both its forms, including the separated empty value (`--composer-dir=` currently rejects empty before dispatch). `--worktree=` or `--worktree ''` must not enter the preflight even though the stored path is empty. Preserve current non-fast-path behavior where possible. Route all other invocations to unchanged full implementation; broad heuristics for PHP options are unsafe.
2. **Runner-only process with existing ownership.** Before project resolution/manifests, retain Docker daemon check and `m2t_exec_identity_start` (state namespace, bounded orphan reconciliation, unique receipt/token/lock and interrupt trap), then `m2t_ensure_runner_image`. Run under host UID/GID with the full-path `--rm --cidfile --name` and invocation labels, `--network none`, isolated HOME tmpfs, explicit PHP argv, stdin/TTY rules, no source/vendor/Git mounts and no Composer auth environment; choose a runner-valid working directory independent of `/project`. Use the existing verified-ID `m2t_exec_container_capture` and `m2t_exec_cleanup` (including EXIT guard) rather than name-based cleanup, preserving signal/status and cleanup-error precedence. Empty receipt may be removed on cleanup; no disposable volume, vendor lock or snapshot is created by the preflight itself. The bounded recovery pass may remove only *previous* proven orphans per #36, so do not claim that the preflight makes zero Docker volume calls. Use existing timing helpers and explicit safe skipped-phase diagnostics; prefer a small helper in `cmd_exec.sh` and avoid changing full-path execution.
3. **Benchmark a single hypothesis.** Measure the integrated `c96800f` full-path baseline and candidate fast-path `php -v` against the same runner image ID, Docker host, cache and working directory; distinguish the project-dependent baseline from the no-project candidate, and record daemon/image cold versus warm, reconciliation/identity overhead, stderr stage durations, wall time and any runner-minute implications. Collect available existing timing evidence first; where repeated comparable runs are unavailable, call benefit provisional. Do not run expensive unrelated Magento tests for a simple preflight. Original `85865ace` describes old code, not a measured baseline.

## Risks / Trade-offs

- Runner image creation may still dominate cold start → report the `exec image` phase rather than promising a time threshold.
- Loose matching, particularly value-empty-but-present selectors, could bypass credentials, source or coverage → exact argv plus independent selector-presence/flag guard; negative Bats cases for both empty selector forms, each flag and unknown commands.
- A fast-path process could leak auth or contend with concurrent full exec → minimal Docker arguments/environment, distinct per-invocation locks and verified identities; no new source/vendor volumes or cache locks; real-Docker concurrency/credential and orphan-recovery checks.
- Skipping #36 identity/reconciliation or launching a nameless/unverified container would weaken the merged safety contract → preserve receipt/lock, `--cidfile`, labels, verified-ID cleanup and bounded recovery, including nonzero and signal paths.
- Existing tests expect `php -v` to take the full route → change only tests exercising the new default preflight; retain full-path checks with explicit project selection or project-dependent PHP command.

## Migration Plan

No new persistent state or migration; the fast path uses #36's existing ephemeral receipt/lock. Rollback consists of removing the narrow dispatch and restoring the previous spec/test expectations; other `exec` behavior, recovery and cache identities remain unchanged.
