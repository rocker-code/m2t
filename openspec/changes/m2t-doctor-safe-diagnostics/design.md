# Design

## Context

At base `85865ace62da300769f1a30791446146bc3e06d5`, `cli.sh` dispatches commands after creating a scratch directory and its EXIT trap; `m2t_require_docker` exits on the first failed prerequisite. `image.sh`'s normal ensure path pulls/builds. `worktree.sh`'s state helper creates directories and `lock.sh`'s status helper opens locks for append, so these must not be called by a read-only doctor. `cmd_status.sh`/`instance.sh` already establish instance identity via Docker labels; `cmd_exec.sh` uses disposable `m2t.kind=exec` volumes and a distinct `m2t.kind=exec-vendor` shared cache. #36 may later add ownership metadata/recovery but is not merged or a source of truth for this plan.

## Goals / Non-Goals

**Goals:** best-effort independent checks without side effects, explicit unknown/not-applicable states, precedence-safe credential presence, conservative resource labels and actionable outcomes.

**Non-Goals:** prove remote registry access, verify credential validity, infer safe deletion from names/empty container lists, invoke cleanup or claim #36's implementation, add JSON or rewire existing execution.

## Decisions

1. **Dedicated command path and check aggregation.** Add `cmd_doctor.sh` to the host CLI source list/dispatch. Avoid `m2t_require_docker`, `m2t_ensure_runner_image`, `m2t_select_worktree`'s exiting semantics and host-state directory creation. Skip the existing scratch-directory creation for doctor (or restructure dispatch equivalently) so even its successful path creates no persistent/transient diagnostic files. Evaluate checks independently; render fixed `[OK]`, `[WARN]`, `[FAIL]`, `[UNKNOWN]`, `[N/A]` categories with short next actions; return `0` for essential success, `78` for failed/inconclusive essential prerequisites, `65` for invalid explicit worktree, `64` for invalid args. Image absent but normal build/pull available is a warning, not proof of authentication failure; contextual credentials absent are a failure only where a build needs them, otherwise a warning/not applicable. Alternative: reuse existing fail-fast helpers; rejected because they exit early or mutate.

2. **Scope, image and credentials without side effects.** Canonicalize an explicit path, enforce the existing Magento layout for that option, and detect implicit Magento layout from CWD; absent implicit context is N/A, not exit 65. Check the executing CLI location/PATH without executing installers. Resolve the configured image string from `M2T_RUNNER_IMAGE`, installed `runner-image`, published default or local source hash as in `image.sh`; inspect local Docker image only after daemon confirmation. Do not call `docker pull`, `docker build`, `docker login` or registry probes. Inspect `COMPOSER_AUTH` only for nonempty presence; otherwise inspect the configured credential file with a file readability/type check, never `cat`, hash, path echo, or shell xtrace. Alternative: validate JSON or perform a network login; rejected because it reads/transmits secrets and exceeds diagnosis.

3. **Evidence-ranked resources.** Query Docker label-filtered containers, volumes and networks with bounded read-only commands, inspect exact labels/names only after confirming Docker queries succeeded, and use path/lock checks that do not create lock files or state directories. Report selected worktree instances separately from other managed instances. `m2t.kind=exec` is an observed disposable volume, but absence of a container does not prove an orphan while a copy/build might still be active; report possible leftover and manual inspection only. `m2t.kind=vendor` and `m2t.kind=exec-vendor` are caches; never conflate with disposable exec volumes. Unit/other managed labels remain observed, not assumed safe to remove. Any failed probe, mismatched label, missing lock evidence or concurrent transition downgrades to UNKNOWN, never confirms emptiness or cleanup eligibility. Alternative: reuse `gc` logic or list by name prefix; rejected because `gc` removes resources and prefixes do not prove ownership.

4. **Test against side effects and uncertainty.** Existing `tests/cli/helpers.bash` Docker stub and `tests/cli/help.bats`, `status.bats`, `gc.bats`, `exec.bats` cover neighboring contracts. Add doctor Bats cases with a logging stub to assert forbidden Docker verbs and absent state/files, plus output/exit/sanitization and multi-resource ambiguity. A focused `tests/live/doctor.sh` fixture (or analogous existing live harness) can create isolated labeled fixtures and verify observation only, cleaning up fixture-owned resources itself after the command; no precious checkout or credentials. Run `tests/run.sh tests/cli/doctor.bats tests/cli/help.bats`, then full `tests/run.sh`, image smoke/ShellCheck gates applicable in CI. Do not start Magento services.

## Risks / Trade-offs

- [Docker lists change during observation] → recheck as needed and degrade to unknown; never assert safe deletion.
- [CLI temp/state helpers silently write] → isolate doctor dispatch and assert no host-state changes in tests.
- [Credential values in shell errors or inspection templates] → fixed text only, suppress raw stderr, no content/secret-path output; test sentinel against stdout/stderr.
- [Image absent on first launch] → report local absence and normal setup action rather than falsely saying private registry denied access.
- [#36 changes exec labels or liveness] → re-read merged code/specs and adapt the doctor resource adapter before Apply; never pre-implement its recovery or duplicate cleanup.

## Migration Plan

Additive command only; no on-disk migration. Rollback removes the doctor dispatch/docs while leaving status, gc, exec and managed Docker resources untouched. Revalidate behavior against #36's merged resource contract if it lands first.

## Planning evidence and proving matrix

| Scenario / risk | Boundary | Proving check | Status before Apply |
| --- | --- | --- | --- |
| Outside checkout, explicit valid/invalid worktree (T5) | CLI parsing/worktree selection | new `tests/cli/doctor.bats` plus help case | pending |
| Docker missing/Compose missing/daemon down, no false empty report (T2) | Docker probe chain | stubbed Bats with per-call failures | pending |
| Local image missing vs cached, no build/pull (T2) | image reference and Docker inspect | stubbed Bats, forbidden-verb log | pending |
| Credential env/file/absent and sentinel never exposed (T3) | host credential check | Bats stdout/stderr sentinel and unreadable fixture | pending |
| Active instance, cache, disposable volume, ambiguous label/lock (T1/T4) | labels + liveness | Bats stub and focused isolated Docker fixture | pending |
| All paths non-mutating; status and summary (T1–T5) | CLI/host/Docker | snapshot fixture/state + stub command log; focused then full `tests/run.sh` | pending |

No changed shared config/default or cross-cutting test runner; existing `cmd_status.sh`, `cmd_gc.sh`, `cmd_exec.sh` are consumers of the same labels but must retain their behavior. Test prerequisites: Docker available for `tests/run.sh`, disposable names/volumes for live check, `tests/Dockerfile` Bats image; assert mounted checkout is this issue branch before running costly gates. No Magento fixture, database, Composer network or secrets required. Policy read at base SHA: global `skills/implement-issue/references/TEST_STRATEGY.md`, `INCREMENTAL_DELIVERY.md`, `WORKTREES.md`; compare again in Apply.
