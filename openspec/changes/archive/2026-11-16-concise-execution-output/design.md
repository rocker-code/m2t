# Design

## Context

See proposal.md. At base `ed0aced7`, `run_registry.sh` starts test/GraphQL records after argument/worktree checks and forwards stdout/stderr with two process-substitution `tee` workers; EXIT in `cli.sh` drains/finalizes and removes `M2T_TMP`. `cmd_unit.sh` and `cmd_exec.sh` invoke Docker directly and have no persistent run registry. The latter tracks disposable volumes/container IDs and signals independently. `cmd_batch.sh` starts child test commands and copies their existing evidence. Existing specs require live output and must change together.

## Goals / Non-Goals

**Goals:** One bounded operational return policy with complete private host diagnostics, original functional failure precedence, honest log availability and no new streaming flag. Respect unchanged `m2t.run` v1, report flags, batch and sandbox lifecycles, CLI argument passing and data-returning commands.

**Non-Goals:** New public `runs` kind/schema for unit/exec, external aggregation, automatic successful-log inspection, credentials sanitization of untrusted program output, fixing #45's vendor cache or implementing #47's SQL command.

## Decisions

1. **Capture at the host CLI boundary rather than suppress individual Docker commands.** Establish an invocation-scoped private XDG state log before the first capturable preparation stage; use shell FD routing to log operational stdout/stderr, retaining dedicated original stderr for bounded messages. Existing `run_registry.sh` owns test/GraphQL records and `output.log`; unit/exec receive private independent receipts with equivalent identifiers. Avoid duplicate metadata schema or moving logs into `M2T_TMP`/containers. Reuse `m2t_state_dir`, private permissions, run retention policy for registered commands; define and document the lifecycle for unit/exec receipts without advertising them as `m2t runs`. Alternative per-command redirection misses helper output, traps and early failures.
2. **Single terminal summary after verified drain/finalization.** Capture stage and status using existing `m2t_stage_*`, `m2t_run_finalize`, JUnit counts and timing evidence; print a small stderr result from the outer EXIT after resource cleanup and logging drain. A known stage is named; otherwise say unknown. Do not emit raw selection, untrusted argv or counts without attributable JUnit. Keep `m2t.run` states and GraphQL hygiene precedence. Maintain original nonzero result on later cleanup/logging failure; if logging alone fails after functional success, return a nonzero evidence failure instead of claiming a fully verified pass. Alternative preserving fail-open `tee` would make hidden data loss indistinguishable from complete evidence.
3. **Handle capture failures and signals explicitly.** Ensure logger FD/process lifetimes are bounded and checked, mark partial capture on forced drain, detect write failure even when producer exits zero, and report no log path unless a readable host log was actually created. No false success from pipeline, subshell, `tee` or log-publishing failures. Catchable interruption retains available partial log and status 130; never assume SIGKILL can be finalized. Restrict log paths and disallow symlink traversal; unredacted tool logs remain private and exports remain opt-in.
4. **Keep program interfaces literal.** `exec --` argv, stdin, source/Git authority and original tool status are unchanged. Interactive TTY may be allocated only if its combined output can be captured faithfully; adapt Docker stream wiring without turning return into a native-output channel. Keep SQL and other future data-returning commands outside the execution-output routing. Preserve `runs --json` and batch query schemas rather than inventing a global summary JSON API.
5. **Consolidate tests around existing boundaries.** Extend `tests/cli/{runs,timings,unit,exec,groups,graphql-command}.bats` and runner fixtures: assert bounded caller output, real host log contents, phase/status/log on early/runtime failure, no false pass on zero tests, I/O failure, interruption/cleanup, original flags/stdin, batch child receipts and privacy. Use representative Docker tests for real capture and cleanup, not duplicate every scenario in every suite. Compare base/candidate bytes and lines of returned text and log proof; do not infer token savings.

## Risks / Trade-offs

- Process substitution can lose asynchronous write failures → checked drain/status and artifact integrity before success claim; preserve earlier functional failure.
- Existing no-record validation failures versus requested early-failure log → start capture as early as safe without publishing unqueryable run ID; invalid arguments remain exit 64/65 and receive concise diagnostic even if log is unavailable.
- Logs can contain tool-emitted secrets → private host permissions and opt-in export warning; do not claim arbitrary tool output is redacted.
- Batch child summaries can multiply → bound per-group transitions and terminal aggregate independently, retain child evidence; do not erase batch statuses.
- TTY has merged streams and stdin semantics → test interactive and piped paths; preserve process behavior without live-output escape.

## Migration Plan

Update implementation and tests under the feature branch; sync modified delta specs only after implementation verification and strict validation, then archive there. Migrate docs and `skills/m2t-integration-tests/SKILL.md` together; coordinate #39 and dependent consumers on final contract. Rollback is a code/spec revision, not deletion of existing logs or weakening of v1 run records.
