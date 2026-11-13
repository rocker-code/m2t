# Design

## Context

See proposal.md. At base `ed0aced73a070f5203c439e81a0aa62ec0ff0477`, `skills/m2t-integration-tests/SKILL.md` already documents many correct features but retains a skill-relative `bash` fallback (line 34), manual Docker inspection/removal after unit SIGKILL (lines 118–121), and automatic `reset` after interruption (line 252). `tests/installer/distribution_test.py` packages every file under `skills/m2t-integration-tests/` and checks OpenCode/Codex destination files (lines 33–47, 109–110), but this is stubbed filesystem evidence, not actual agent discovery. `openspec/specs/environment-diagnostics`, `composer-vendor-credentials`, and `container-php-execution` contain the read-only doctor, fixed-HOME auth and strict unselected PHP-version preflight contracts. #31 PR #33 has merged; its active OpenSpec task 3.2 and authenticated post-merge agent proof remain pending.

## Goals / Non-Goals

**Goals:** Make the skill's first-use, diagnosis and preservation rules consistent with the delivered public CLI, while retaining detailed existing examples and access warnings. Plan proof at the instruction, package and real-agent boundary without conflating them.

**Non-Goals:** No new CLI modes, backend recovery, global installer redesign, secret management, Docker cleanup wrapper, consumer repository modification or extra language-specific framework.

## Decisions

1. **One public invocation surface.** Start with `m2t doctor` (read-only) when troubleshooting or checking prerequisites and `m2t exec -- php -v` as the exact independent smoke; project-dependent commands keep their existing `test`, `unit`, `graphql`, `exec`, `runs` and hooks forms. In a source checkout of m2t, retain documented CLI development/build behavior rather than teaching agents to call the bundled script as a fallback. If PATH is wrong, diagnose/install per #31, not `bash <skill>/scripts/m2t`. Alternative: preserve fallback for legacy skill-only installs; rejected because it masks missing global distribution and can use an unintended revision.
2. **Failure classification before any recovery.** Treat doctor as observation, not proof of a safely removable volume or valid credential. Await actual cold image/vendor setup stages; for errors inspect native CLI diagnosis, use public `status`/`runs show` for the selected run, allow the CLI to reconcile its own proven **exec volume** orphan, and consider scoped `reset`/`down` only when a broken instance is evidenced and state discard is authorized. `skills/m2t-integration-tests/scripts/lib/cmd_exec.sh` contains bounded exec recovery; `cmd_doctor.sh` observes unit jobs and says no deletion is proven safe. README lines 413–435 currently recommend manual Docker cleanup for SIGKILLed unit containers, but no matching CLI cleanup is implemented. The skill must honestly report that operational limit and escalate exceptional human/operator action while preserving the container; it must not promise public recovery for unit or prescribe `docker ps`, `docker rm`, `volume rm`, `prune` or indiscriminate `gc` as an agent action. Alternative: add a new unit cleanup CLI in #39; rejected as backend scope creep and not approved by the issue.
3. **Fixed-HOME auth is a prerequisite, not an agent-managed artifact.** The operator configures `$HOME/.composer/auth.json` when vendor is needed, including warm-cache paths; agents do not read, copy, export, discover alternate files or log secrets. Strict unselected `m2t exec -- php -v` and doctor need no auth. Alternatives: project-local auth or `COMPOSER_AUTH` per command; ruled out by #35.
4. **Package content follows existing installer.** Edit `SKILL.md` and add minimal focused tests of instruction text/scenarios, including installing the revised skill with isolated HOME and the existing stubbed installer fixture. Preserve the existing detailed sections on PHPUnit/JUnit/live progress, `--write`/`--git`, GraphQL sandbox, run records and worktree isolation rather than replacing them with a terse checklist. The parent `tests/installer/distribution_test.py` stub verifies bytes and destinations, not agent selection.

## Requirement → evidence matrix

| ID / acceptance | Boundary and fixture | Planned proof |
| --- | --- | --- |
| T1 global skill and simple command | Packaged skill in isolated HOME/XDG; fake `gh` and Docker already in `tests/installer/distribution_test.py` | Extend installer test to assert updated skill bytes at OpenCode/Codex destinations and focused instruction checks for exact `m2t exec -- php -v`; **real post-merge authenticated install/update and fresh OpenCode/Codex session invocation remains pending #31 task 3.2**, never counted as passed by stubs. |
| T2 explicit other worktree | Agent instruction fixture for selected vs current checkout | Assert global `--worktree` examples and no skill-relative fallback; existing CLI selector coverage `tests/cli/worktree.bats`, `tests/cli/exec.bats` reused, no extra CLI code. |
| T3 cold cache/global auth | Fixed-HOME prerequisite and runner-only exception | Instruction scenario verifies no credential search/export and cold progress; existing `tests/cli/vendor.bats` and `tests/cli/exec.bats` prove CLI behavior. |
| T4 timeout/orphan | Doctor read-only, CLI bounded **exec** recovery, state can be active/ambiguous; unit SIGKILL has no public cleanup | Instruction scenario rejects agent-performed Docker deletion and uses public diagnosis, then escalates unit-orphan exception; existing `tests/cli/doctor.bats`, `tests/cli/exec.bats` prove bounded exec behavior. No destructive recovery during test. |
| T5 failing tests | PHPUnit native output/code, pre-run environment errors, GraphQL/unit/hook contexts | Instruction check retains failure classification, JUnit and logs; reuse `tests/cli/progress.bats`, `tests/cli/unit.bats`, `tests/cli/graphql-command.bats`, `tests/cli/hooks.bats` for unchanged behavior. |

Focused preflight: `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest tests/installer/distribution_test.py` (or `python3 -m unittest discover -s tests/installer -p '*test.py'` if module import differs), plus new instruction test. Check installed Python/toolchain and fixture location before running; no Magento services, Composer credentials or Docker daemon required with the stub. Final applicable repository checks: inspect `tests/run.sh` and CI before Apply; rerun relevant installer/CLI gates on the final candidate, and collect distinct authenticated/new-session proof separately when the #31 environment is available. No test execution is claimed in planning.

## Risks / Trade-offs

- [Legacy skill-only installations no longer have a fallback] → explain global installation/PATH remediation; do not imply a running shell gained a new PATH automatically.
- [Rewording can accidentally delete GraphQL, unit, hook or evidence safeguards] → diff-review against the current skill and explicit preservation assertions.
- [A read-only doctor reports an ambiguous orphan] → never convert that observation into deletion permission; rely on actual CLI recovery only for eligible exec volumes; identify unit SIGKILL as a documented operator escalation, not a recovered case.
- [Stubbed tests appear green while real discovery is unverified] → record the #31 task 3.2 evidence gate in proposal, tasks and handoff; do not close T1 from fixtures.

## Migration Plan

The existing #31 installer bundles all skill resources in a pinned package; publish this skill change via the normal OpenSpec archive/PR path. Existing installations retain their prior revision until explicit authenticated update. Verify new package bytes and destination links; retain previous package on failed update. Record the requested contract handoff to my-ai-skills only if its generic workflow actually consumes M2T, without changing that repository here.
