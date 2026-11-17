# Design

## Context

See proposal.md. The #39 branch at `f7b61cc` already implemented global `m2t` invocation, fixed-HOME auth, worktree choice and conservative Docker recovery. The #46 merge at `bc4bd81` changed the CLI and most skill prose, but the synced `agent-test-guidance` still requires "default live progress", "native output" and phase/progress evidence on the caller stream. `SKILL.md` still says "Follow announced phases and progress" and "Composer error printed above"; `tests/installer/agent_guidance_test.py` asserts that obsolete phrase. README's unit SIGKILL correction survives the merge, while #46 documents private host logs and bounded results.

## Goals / Non-Goals

**Goals:** Make the single agent-facing spec and distributed instructions truthful for the merged CLI without weakening #39 safety boundaries, caller exit codes, report exports or evidence integrity. Verify package bytes and prose separately from real agent discovery.

**Non-Goals:** No capture/backend changes, CLI mode flags, installer rewrites, fresh agent discovery claims based only on stubs, broad README rewrite or mutation of the archived #39 implementation record.

## Decisions

1. **Incremental correction rather than rewriting history.** Keep `openspec/changes/archive/2026-11-13-simplify-m2t-agent-skill/` untouched and make a new MODIFIED delta for the synced `agent-test-guidance` requirements. Sync/archive this change during Apply alongside skill/test fixes. Alternative: edit the old archive and main spec directly; rejected because the old archive is evidence of a different reviewed revision and would make the historical checkboxes misleading.
2. **Treat absence of streaming as expected, not a hung cold build.** The caller can see a bounded stage transition but not ongoing per-test progress. For `test`/`graphql`, use the run ID and read-only `runs show --json` / `runs verify` to correlate state; consult the private log only to diagnose failure or a concrete unresolved stall. `unit`/`exec` have private execution receipts/logs, not `m2t.run`, so never route them to `runs show`. Alternative: add a verbose flag or always tail logs; rejected by #46 and sensitive-log minimization.
3. **Preserve every independent #39 boundary.** Retain global PATH, `--worktree`, runner-only `exec -- php -v`, fixed-HOME auth delegated to operator, `--write`/`--git`, scoped reset/down only with authorization, and no manual Docker or shared cache removal. Review README link and skill together but change README only if its merged text proves contradictory. Alternative: replace the skill wholesale with a short checklist; rejected because it would erase valuable GraphQL/unit/hook and evidence guidance.
4. **Separate layers of proof.** Focused static instruction tests should assert the new no-live/no-verbose contract and reject obsolete directives; installer fixture should prove skill bytes at OpenCode/Codex destinations. CLI output mechanics are already #46's tested producer contract, so reuse its existing tests without adding a duplicate backend matrix. Authenticated install/update plus fresh agent session invocation is independent operational evidence and must remain pending until actually run.

## Requirement → boundary → evidence

| Scenario | Boundary / risk | Focused proving check at Apply |
| --- | --- | --- |
| Cold preparation and preflight | No live stream; unselected runner-only `exec` needs no vendor/auth | Update `tests/installer/agent_guidance_test.py` to reject "Follow announced phases" and require bounded transition/log guidance; reuse `tests/cli/exec.bats` and `tests/cli/vendor.bats` producer tests. |
| Failure before or during test | Stage/exit/log availability and no false pass; incomplete logs not complete | Focused instruction check and existing `tests/cli/{progress,unit,graphql-command,exec}.bats`; do not change runtime. |
| Distinct stores and privacy | `runs` v1 only for test/GraphQL; unit/exec receipts; opt-in unredacted export | Instruction assertions of separate paths and on-demand log use; compare producer `openspec/specs/execution-output-policy/spec.md` and registry spec. |
| Worktree/auth/recovery/safety | Preserve #39 T1–T4 and README linked SIGKILL warning | Existing `agent_guidance_test.py` and isolated HOME `distribution_test.py`; reuse CLI `worktree/doctor/exec` checks; do not reset or remove resources in a fixture. |
| Global distribution | Stubbed package equality is not actual agent invocation | Installer fixture plus separately recorded authenticated update and fresh OpenCode/Codex discovery/invocation; mark latter NOT RUN until environment is verified. |

Before expensive runs, confirm test file/fixture discovery, installed Python/Bats/Docker prerequisites, exact mounted checkout and sandbox isolation. Focus first on `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests/installer -p '*test.py'`, then relevant CLI Bats; final repository-required `tests/run.sh` and hosted exact-head gates remain distinct. The historical #39 local run against the pre-#46 candidate is not final candidate evidence. Policy read: `/home/beto/.config/opencode/skills/implement-issue/references/{WORKTREES,TEST_STRATEGY,INCREMENTAL_DELIVERY}.md` during planning at `bc4bd81`; recheck installed policy on fresh Apply.

## Risks / Trade-offs

- [Automatic merge hides semantic contradiction] → scan skill, synced main spec, test literals and linked README before claiming alignment.
- [Log paths may contain sensitive output] → inspect only needed private sections on failure; no default log export or secret disclosure.
- [A bounded summary is mistaken for adequate proof] → require original exit and verified evidence where applicable; never infer test execution from a failure before PHPUnit.
- [Fresh-agent acceptance is blocked by missing external proof] → record fixture versus operational gate separately, without claiming #31 resolution from historical comments.

## Migration Plan

The fresh Apply session verifies pinned artifacts, edits the narrowly scoped skill and static tests, syncs the delta into the main spec, archives the incremental change on this branch, validates and commits. Global installations require an authenticated update to obtain the new bytes; existing installs are not silently modified. Rollback is a new correction to the installed skill/spec, not an edit to either historical archive.
