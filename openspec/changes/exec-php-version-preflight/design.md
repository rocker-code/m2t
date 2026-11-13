# Design

## Context

See `proposal.md`. At base `85865ace62da300769f1a30791446146bc3e06d5`, `m2t_cmd_exec` in `cmd_exec.sh` resolves the Composer project and hashes manifests before image selection, then copies a full sanitized source volume, possibly builds vendor and runs the tool. Existing `openspec/specs/container-php-execution/spec.md` requires project resolution for ordinary execution; the delta makes one explicit exception. CLI `tests/cli/exec.bats` and real-Docker `tests/live/exec.sh` already exercise the full path. Existing `m2t_stage_start/end` logs elapsed stages. No comparable timed baseline was supplied; the issue's >120-second report is unverified and cannot identify the slow phase.

## Goals / Non-Goals

**Goals:** One auditable and isolated fast route for the exact `php -v` command, with a small preservation matrix and comparable cold/warm measurement.

**Non-Goals:** General command classification, shortcuts for Composer/GrumPHP/PHPUnit, vendor-cache changes, arbitrary PHP arguments, Magento setup optimization, fixed latency guarantee.

## Decisions

1. **Dispatch before project resolution and manifest access.** Gate on argv count 2 and exact bytes `php` and `-v`, *absence of both selectors* `--worktree` and `--composer-dir` (not emptiness of their stored values), and false `--write`, `--git`, `--require-coverage-driver`. The global CLI parser currently initializes `M2T_WORKTREE_ARG=` and accepts `--worktree=`; the exec parser initializes `composer_dir=''` and accepts separated `--composer-dir ''`. Track selector presence independently at both parse boundaries, including `--worktree=`, `--worktree ''`, `--composer-dir=`, and `--composer-dir ''`; passing an empty selector must go through the full path (or be rejected before the tool), never the fast route. Preserve current non-fast-path behavior where possible. Route all other invocations to unchanged full implementation; broad heuristics for PHP options are unsafe.
2. **Runner-only process.** Keep Docker daemon and `m2t_ensure_runner_image` checks, run under host UID/GID with `--rm`, `--network none`, isolated HOME tmpfs, explicit PHP argv, stdin/TTY rules, no source/vendor/Git mounts and no Composer auth environment. Avoid creating named volumes, vendor locks or snapshot and never expose host HOME/socket. Use the existing stage timing helpers and explicit safe skipped-phase diagnostics; keep signal/status and cleanup precedence consistent with full exec. Prefer a small helper in `cmd_exec.sh` to avoid changing general-purpose execution.
3. **Benchmark a single hypothesis.** Measure baseline full-path and candidate fast-path `php -v` against the same base/candidate image ID, Docker host, cache and working directory; record daemon/image cold versus warm separately and stderr stage durations, wall time and any runner-minute implications. Collect available existing timing evidence first; where repeated comparable runs are unavailable, call benefit provisional. Do not run expensive unrelated Magento tests for a simple preflight. Baseline `85865ace` describes code, not a measured timing result.

## Risks / Trade-offs

- Runner image creation may still dominate cold start → report the `exec image` phase rather than promising a time threshold.
- Loose matching, particularly value-empty-but-present selectors, could bypass credentials, source or coverage → exact argv plus independent selector-presence/flag guard; negative Bats cases for both empty selector forms, each flag and unknown commands.
- A fast-path process could leak auth or contend with concurrent full exec → minimal Docker arguments/environment, no shared mutable volumes or locks, real-Docker concurrency/credential checks.
- Existing tests expect `php -v` to take the full route → change only tests exercising the new default preflight; retain full-path checks with explicit project selection or project-dependent PHP command.

## Migration Plan

No persistent state or migration. Rollback consists of removing the narrow dispatch and restoring the previous spec/test expectations; other `exec` behavior and cache identities remain unchanged.
