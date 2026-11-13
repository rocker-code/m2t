# Tasks

## 1. Public skill entry and prerequisites

- [ ] 1.1 Revise `skills/m2t-integration-tests/SKILL.md` to select only global `m2t` commands in normal use, preserve source-checkout development mode, explain missing PATH and choose `--worktree` only for another target; verify focused instruction checks for current/other checkout and strict `m2t exec -- php -v` pass.
- [ ] 1.2 Document cold image/vendor stages, fixed-HOME authentication owned by the operator and no agent credential access or per-run export; verify instruction scenarios distinguish unselected runner-only exec from vendor-dependent operations and preserve existing `--write`/`--git` warnings.

## 2. Failure and test-result guidance

- [ ] 2.1 Replace agent-directed Docker/SIGKILL cleanup and automatic reset guidance in the skill **and its linked README unit-SIGKILL paragraph only** with native error classification, read-only doctor/status, bounded **exec-only** CLI recovery, explicit unit SIGKILL human/operator escalation and scoped public reset only with evidenced need/authorization; verify focused checks of both linked surfaces reject agent Docker deletion and shared-cache removal while retaining README unit security information.
- [ ] 2.2 Retain integration, unit, GraphQL, hooks, run evidence, live logs, JUnit and original exit semantics; verify focused failing-test versus pre-run-failure scenarios and review diff against the original skill for preservation.

## 3. Package and integration verification

- [ ] 3.1 Extend `tests/installer/distribution_test.py` or a small focused companion to verify revised skill bytes at both global destinations with existing isolated HOME/GitHub/Docker stubs; run installer tests with bytecode disabled, reporting results as package/fixture proof only.
- [ ] 3.2 Run appropriate unchanged CLI selector/diagnostic and failure-path tests, official strict OpenSpec validation and repository-required checks in the implementation session; record exact commands/results and any environment limits without substituting local fixture success for real new-session agent discovery.

## Workflow follow-up

- Review/archive/sync the validated change on the issue branch before PR; revalidate the final change and self-review the exact revision.
- #31 task 3.2 still requires post-merge authenticated install/update and real fresh OpenCode/Codex skill discovery; perform the #39 updated-skill fresh-session invocation acceptance when that environment/evidence is available. Do not claim T1 fully proven from stubbed package tests or close this acceptance while evidence is pending.
- If a generic my-ai-skills workflow actually orchestrates M2T, hand off the verified CLI contract to that repository without taking a new dependency in this change.
