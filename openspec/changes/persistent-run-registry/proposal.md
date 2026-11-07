# Proposal

## Why

`m2t test` and `m2t graphql` leave no per-execution record: the only trace is `instances/<instance>.last-run` (an mtime plus a worktree path) that `down`, `reset --scope graphql` and `gc` delete, and JUnit/timings exist on the host only when `--junit`/`--timings` were passed. In the Rancho milestone 31 incidents (issue #12) coordinators announced a suite as running when no PHPUnit process or recoverable JUnit existed, and roughly 38 minutes went into recovering evidence. Workflow consumers (my-ai-skills #31 evidence handoff, #32 verified run state) and grouped runs (M2T #15) need a versioned, verifiable record of what ran, on which code, with which result.

## What Changes

- Every `m2t test` and `m2t graphql` invocation that passes argument validation is assigned a run ID before services are prepared and gets a run directory under the M2T host state directory (`$XDG_STATE_HOME/m2t/runs/<run-id>/`), outside all Docker volumes and worktrees.
- The run directory captures the combined CLI output log (tee; live output unchanged), phase timings and only a JUnit report attributable to this invocation, independent of `--junit`/`--timings`, which keep writing to their explicit host paths exactly as today. An early failure cannot reuse an older runner report.
- A versioned structured document `run.json` (`schema: "m2t.run"`, `schema_version: 1`) records identity, code tested (repository, HEAD, branch, working-tree fingerprint including uncommitted and untracked changes, concurrent-change detection), selection without sensitive arguments, relevant non-secret configuration, runner image ID, vendor key, sandbox/instance, optional correlation tags, phase, timestamps, verified state, original exit code, JUnit counts and artifact presence/size/SHA-256. This is private local metadata, not automatically safe to publish.
- States: `preparing`, `running`, `detached`, `passed`, `failed`, `interrupted`, `incomplete`. Liveness is proven by a per-run `flock` plus original CLI identity and, after host loss, by a runner session tagged with the run ID and process start identity; an orphaned CLI child/tee alone yields unknown `incomplete`, never a claim of active runner. `incomplete` is re-verifiable, not success or failure.
- New command `m2t runs` (list, `show`, `export`, `verify`, `fingerprint`), human and `--json` output; each query reconciles non-terminal records and reports the verification source and time.
- Portable export directory with relative artifact names and `SHA256SUMS` covering the exported `run.json` and every included artifact; `verify` detects metadata tampering against that manifest. This is integrity, not authenticity: an attacker who can rewrite both files cannot be detected by checksums alone. Logs and JUnit are excluded unless explicitly opted in; the operator reviews the bundle before sharing.
- `--tag key=value` (repeatable) on `test`/`graphql` for optional correlation with a workflow run, issue or stage; `m2t runs --tag` filters by it.
- Explicit retention: `m2t gc --runs-older-than <duration>` prunes terminal records; plain `gc`, `down` and `reset` never delete run history.
- Runner scripts record the run ID beside the existing session ID so a detached runner can be attributed to its run.
- No change to PHPUnit stdout, exit codes, instance isolation, locking, `m2t status` output or existing report options. One informational stderr line announcing the run ID is added.

## Capabilities

### New Capabilities

- `test-run-registry`: per-execution records, verified run state and reconciliation, code identity, persisted artifacts with integrity, the `m2t.run` v1 structured contract, query/export/verify commands and retention.

### Modified Capabilities

(none — existing `graphql-functional-execution`, `test-job-lifecycle`, `test-run-observability`, `test-service-readiness` and `worktree-snapshot-boundaries` requirements are preserved unchanged and regression-tested.)

## Impact

- Host CLI: new `lib/run_registry.sh` and `lib/cmd_runs.sh`; small hooks in `lib/cli.sh` (dispatch, usage, EXIT finalizer), `scripts/m2t` (lib list), `lib/common.sh` (timing mirror), `lib/cmd_test.sh`, `lib/cmd_graphql.sh` (register, mark running, always collect runner reports), `lib/cmd_gc.sh` (`--runs-older-than`).
- Runner: `runner/bin/m2t-run` and `runner/bin/m2t-graphql` write per-session run attribution beside `run.sid`; changes the local runner image hash (and thus local vendor keys) once.
- Tests: new Bats suites under `tests/cli/`, `tests/cli/helpers.bash` lib list; existing timings/status/lock/graphql-command suites must keep passing.
- Docs: README (pt), SKILL.md.
- Consumers: my-ai-skills #31/#32 and M2T #15 consume `m2t.run` v1 after this merges (final contract freeze against merged code). No change to other repositories.
- Baseline: `origin/main` at `1130e676ba2e674370786e15e8717fd5a0995cf6` includes #13/#14 and merged #11/PR #18 (final reviewed head `5ac20d53d853d1a2e54556322ae8a64f28cbe44f`). Incorporated by normal merge, not rebase/force-push. The old plan review at `8c9598772d3a77cd8b178ae2c279bbedca4aa055` does not approve this revision.
- Reconciliation: retain stage finalization, native non-TTY progress, GraphQL empty/skipped-only discovery rejection, baseline restoration/quarantine and earlier-failure precedence, bounded AMQP recovery and exact runtime snapshot exclusions. The #11 failure-stage token remains advisory; the new run attribution is a separate proof boundary. Detailed AC1–AC7/T1–T5 mapping and fresh-session gates are in design.md.
