# Tasks

## 1. Reconcile distributed guidance

- [ ] 1.1 Correct cold-run, vendor-error, test-failure and interruption wording in `skills/m2t-integration-tests/SKILL.md` to consume #46's bounded result/private log contract; verify no advice expects live phase/native output or a verbose mode and preserve global CLI, auth, worktree and no-manual-Docker safeguards with focused instruction checks.
- [ ] 1.2 Clarify `test`/`graphql` versus `unit`/`exec` evidence stores, on-demand failure logs, partial/unavailable capture and opt-in exports in the skill; verify relevant focused assertions and compare actual CLI paths and `openspec/specs/execution-output-policy/spec.md`.

## 2. Instruction and package checks

- [ ] 2.1 Revise `tests/installer/agent_guidance_test.py` to reject obsolete live-phase/Composer-printed-above advice and check concise/failure/privacy behavior while retaining old #39 safety assertions; verify the focused unittest passes without bytecode writes.
- [ ] 2.2 Confirm `tests/installer/distribution_test.py` still proves updated skill bytes in both isolated OpenCode and Codex locations (adjust only if necessary); run `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests/installer -p '*test.py'` and label it fixture/package proof, not fresh-agent discovery.

## 3. Integrated contract verification

- [ ] 3.1 Check touched skill against linked README unit-SIGKILL and current #46 docs/spec, then run representative relevant existing CLI Bats and `tests/run.sh` with actual checkout/tool/sandbox preflight; record focused versus full results and unresolved operational agent-discovery proof distinctly. Run strict OpenSpec validation and `git diff --check`; do not count #39's pre-#46 test receipt as proof for this candidate.

## Workflow follow-up

- In a fresh Apply session, verify the exact pinned proposal/review and recheck current policy before writes; never treat this planning session as Apply.
- After implementation and verification, sync the changed `agent-test-guidance` requirement into live `openspec/specs/`, archive this incremental change on the issue branch and inspect both specs and archived artifacts. Commit the result, then obtain final exact-clean-HEAD local and hosted gates.
- Verify authenticated global install/update and a fresh OpenCode/Codex session discovering/invoking the updated skill independently of stub fixtures; if unavailable, keep T1 explicitly pending and do not claim full acceptance. Verify any #31 external evidence directly rather than from an inaccessible historical issue link.
- Preserve the historical `2026-11-13-simplify-m2t-agent-skill` archive and previous implementation; no PR or merge from planning.
