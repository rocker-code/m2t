# Proposal

## Why

Operators currently piece together `m2t status`, Docker probes and credential/image checks to diagnose an unusable environment or leftover resources. Issue [#37](https://github.com/rocker-code/m2t/issues/37) adds one safe, actionable diagnostic entry point without changing the host or conflating uncertain ownership with proven orphans.

## What Changes

- Add `m2t [--worktree <path>] doctor`: a read-only, human-readable report of CLI access, Docker Engine/Compose, selected runner-image *source category* and local availability, Composer credential availability, and aggregate classifications of M2T-managed instances, disposable volumes, caches and relevant locks. Do not print image references, resource names, labels, paths or raw probe output.
- Run useful global checks outside a Magento project; use an applicable current worktree or explicit `--worktree` for contextual checks, and distinguish unavailable/not applicable/uncertain evidence rather than claiming resource ownership or suggesting deletion without proof.
- Print each check's status, safe next action and an overall summary; document exit statuses and operational limits, update CLI help/README/agent skill, and add focused stubbed and Docker-backed checks for read-only and secret-safe behavior.
- No automatic cleanup, pull/build/login, tests, destructive commands, or JSON contract. Issue [#36](https://github.com/rocker-code/m2t/issues/36) owns interrupted-exec recovery; this change can be implemented independently against current labels/locks. If #36 merges at any point before #37 merges, including after #37 Apply/final tests, recheck its final merged ownership/lifecycle contract against doctor, revise and retest #37 where needed, and repeat final validation/review on the updated exact head before merging #37.

## Capabilities

### New Capabilities

- `environment-diagnostics`: Non-mutating installation, environment and managed-resource health assessment with conservative ownership and actionable CLI output.

### Modified Capabilities

None: existing `status`, `gc` and `exec` behavior remains unchanged.

## Impact

CLI dispatch/help and a dedicated diagnostic library under `skills/m2t-integration-tests/scripts/`, existing read-only image/instance/lock conventions, `README.md`, `skills/m2t-integration-tests/SKILL.md`, `tests/cli/` and a focused live fixture. No public API, persistent schema, Magento installation or consumer repository changes.
