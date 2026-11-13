# Proposal

## Why

The shipped agent skill still recommends a path-based launcher fallback, manual Docker cleanup and automatic instance reset even though the public CLI now owns installation, diagnostics and bounded recovery. Agents need instructions consistent with the merged CLI contracts, without claiming that the separate #31 fresh-session discovery acceptance has already been proven.

## What Changes

- Make `m2t <operation>` the only normal invocation path, with `--worktree` when targeting a different checkout; retain the checkout-development mode without reverting to a skill-relative launcher fallback.
- Replace credential hunting and Docker-internal cleanup instructions with fixed-HOME prerequisite guidance and verified public diagnostics/recovery; distinguish a cold build from a hang, infrastructure failure from test failure, and preserve native logs and exit status.
- Preserve integration, GraphQL, unit, hooks, `exec` access limits, evidence and worktree-safety guidance while updating the skill delivered by the existing global installer. Align only the README's linked unit-SIGKILL cleanup paragraph so it cannot route agents indirectly to manual Docker deletion; add focused instruction/distribution checks and a real fresh-session acceptance gate linked to #31.
- No new CLI commands, backend implementation, Docker cleanup scripts, user credential operations or changes to consumer test policies. A separate my-ai-skills integration, if needed, receives a contract handoff rather than a mandatory runtime dependency.

## Capabilities

### New Capabilities
- `agent-test-guidance`: Agent-facing public-command selection, safe diagnostics and preservation of test evidence across globally distributed skill installs.

### Modified Capabilities
None: the existing CLI and global distribution contracts remain unchanged.

## Impact

- Issue: https://github.com/rocker-code/m2t/issues/39; depends on merged #31/#35/#36/#37/#38 public CLI behavior at base `ed0aced73a070f5203c439e81a0aa62ec0ff0477`.
- `skills/m2t-integration-tests/SKILL.md`, the linked unit-SIGKILL subsection of `README.md`, focused skill/documentation instruction fixtures/checks and existing `tests/installer/distribution_test.py`; installer already packages that skill. No production CLI or installer logic change is intended; no broad README refactor.
- #31 remains open: its post-merge authenticated install/update and fresh OpenCode/Codex skill discovery proof is a real operational acceptance prerequisite, not satisfied by stubbed installer tests or the proposal's strict validation.
