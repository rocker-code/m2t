# Proposal

## Why

Issue #39's already archived and partly implemented agent guidance was based on live operational output. Producer #46 (PR #48, merged at `04f027277e127890beb4058817b6d0634ce67645`) instead returns bounded summaries/errors and stores operational detail in private host logs. The merged files have no textual conflict, but the synced #39 spec and several skill/test instructions still contradict that approved contract.

## What Changes

- Reconcile #39's agent guidance with the actual #46 CLI: no live phase, PHPUnit, Composer or tool streaming, and no verbose fallback. For slow cold preparation, use bounded stage transitions when present and read-only structured run/status diagnostics where applicable; do not infer a hang from silence or read complete logs on every successful invocation.
- Guide failure investigation through the reported absolute log path and, for integration/GraphQL only, `m2t runs show <id> --json` / `runs verify <id>`. Distinguish unit/exec private execution receipts from `m2t.run` records, preserve exit status, JUnit/timings and authorized opt-in exports. Never equate a summary, partial/unavailable log or stale record with passing test proof.
- Retain the independently valid #39 global CLI, fixed-HOME auth, worktree selection, hook and access warnings, read-only doctor, bounded exec recovery and no manual Docker/cache deletion. Recheck focused instruction and installer fixtures against the revised contract; record real post-install fresh-agent discovery separately from stubbed package checks.
- Do not implement #46's capture/backend again, add a verbose/streaming switch, read/copy credentials, reset another worktree or silently rewrite the historical #39 archive. This proposal supersedes the stale review of `b00ac7b` for the changed guidance.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `agent-test-guidance`: replace live/native caller-output and cold-phase assumptions with bounded results and private on-demand evidence; retain all unaffected safety and distribution requirements.

## Impact

Issue https://github.com/rocker-code/m2t/issues/39; producer https://github.com/rocker-code/m2t/issues/46. Planning base is merge `bc4bd81` of #39 branch `f7b61cc` with `origin/main` `04f0272`. Apply should edit only `skills/m2t-integration-tests/SKILL.md`, focused `tests/installer/agent_guidance_test.py` and `tests/installer/distribution_test.py` if needed, and synchronize `openspec/specs/agent-test-guidance/spec.md` before archiving. The linked README unit-SIGKILL safety correction and #46 README output documentation are already present; alter them only if an actual contradiction remains. Global installer logic and CLI runtime are not in scope. Authenticated install/update and fresh OpenCode/Codex discovery remain an operational acceptance gate, not something a stub can prove; #31's issue URL was not resolvable during replanning, so verify its actual delivery/evidence before claiming this gate.
