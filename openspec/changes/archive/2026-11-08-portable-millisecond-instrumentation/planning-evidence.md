# Planning evidence and readiness

## Scope / source of truth

- Issue: <https://github.com/rocker-code/m2t/issues/1>, OPEN, no linked branch PR at inventory.
- Owner authorization: [6726168263](https://github.com/rocker-code/m2t/issues/1#issuecomment-6726168263).
- Prerequisite diagnosis: [6726614103](https://github.com/rocker-code/m2t/issues/1#issuecomment-6726614103).
- Branch/worktree: `issue-1-performance-budget`, `/home/beto/Projetos/m2t-worktrees/issue-1-performance-budget`.
- Runtime base: `0f9c12535fcef38356f6d664ea4bea5ee8ab6f43`; parent docs SHA: `8573188722c555d619bf2623b8a728c7c7b1bab2`.
- Read AGENTS.md, AI_WORKFLOW/GITHUB_CONVENTIONS/REVIEW_POLICY/TEST_STRATEGY/CI_PERFORMANCE/WORKTREES protocols; verified origin, worktree inventory and exclusive planner reservation. No source/auth/DDEV operations or heavy tests.
- Refreshed live issue and all comments twice, latest diagnosis 6726614103; no unresolved `[QUESTION]` or newer material decision found. The older baseline comment's valid-sample claim is explicitly superseded by the report update, not silently edited away.
- Ran `.ai-workflow/scripts/issue-context 1 --repo rocker-code/m2t` and `workflow-status` with the same arguments. The latter falsely infers DONE from merged #21 (issue #15) because its search matches `#1` text; this is a heuristic false association, not #1 delivery. Live #1 is OPEN and `gh pr list --head issue-1-performance-budget` is empty. Private JSON outputs are `/tmp/opencode/issue1-clock-planning-context.json` and `/tmp/opencode/issue1-clock-workflow-status.json`; no helper/policy change is in scope. A preliminary `issue-context --help` attempt failed parsing CLI help as JSON; the supported positional invocation above succeeded.

## Audit / exploration / ready gate

`issue-audit` plus `ci-performance-audit` diagnosis: **READY FOR EXPLORE** for
the clock prerequisite; **DIAGNOSED** mechanism, **INSUFFICIENT EVIDENCE** for a
numeric budget. No performance benefit claimed. `optimize-ci` supplied the
single-hypothesis preservation/cost matrix in design.md, not an extra planner.

Applied the installed official `openspec-explore` skill (`/opsx-explore`
workflow) to repository, issue and existing specs, including second exploration
after the recorded diagnosis/authorization refresh. These are agent skill
workflows, not shell executables: no fake slash-command process was run.
`openspec list --json`, `list --specs --json`, relevant complete live specs and
`benchmark-phase-timings` were inspected. No duplicate change matched this
prerequisite. Existing active OPcache/integration-runner/timing changes stay intact.

| Definition of Ready item | Evidence / disposition |
|---|---|
| Objective/problem | Synthetic `.070 -> .426` reproduces negative TSV on immutable helper; scope is correctness prerequisite only |
| Observable expected behavior | Spec scenarios: 356 ms, 2 ms second-boundary, `.070Z`, signed backwards rejection, malformed failure handling |
| Scope/non-goals | Proposal and design D3 inventory; no limit/CI/cleanup/OPcache/sandbox/settings/consumer work |
| Current code/native reuse | common sequential/owned stages, GraphQL inline timers, readiness, registry intervals/UTC; existing Bash/date `%N` |
| Business/auth rules | No business or authorization change; runtime secrets remain outside code identity and tests use synthetic fixtures |
| API/data/error contracts | Same TSV header/columns/valid formatting; invalid clock rejection explicit; same run/batch v1 types/states and timestamp format |
| State/transitions/invariants | Original status, streams, EXIT and cleanup preserved; clock evidence cannot prove liveness, identity or success |
| Localization/errors | Existing English stderr style; generic invalid-clock warning, no raw invalid output |
| Edge cases/compatibility/migration | D1/D2 and risk matrix cover zeros/boundary/negative/malformed, overflow/octal, GNU/uutils, old records unchanged |
| Dependencies/order | No external dependency; prerequisite correction and suitable resources before empirical gate; hosted variability before numeric proposal |
| Tests/acceptance | D4 requirement/boundary/test matrix; existing complete CI retained, cheap focused proof, no speculative heavy run |
| Decisions | Existing authorization/diagnosis plus derived technical choices D1-D4; no unrequested material product decision |
| Blocking questions | None for this bounded prerequisite; numeric budget remains blocked by evidence, not owner approval |

`issue-ready`: **READY FOR PROPOSAL** for the prerequisite only. Official
`openspec-propose` skill then used `openspec context --json`, `new change`,
`status` and per-artifact `instructions` in schema dependency order. Every
required artifact exists; none was skipped. No Apply workflow or runtime edit.

## Executed evidence / not executed

Executed: native host `date --version`, fixed-instant full/narrow conversion,
unchanged common.sh synthetic reproduction (commands/outputs in baseline report),
OpenSpec inventory/context/scaffold/instructions/status and documentation diff
checks. These are not a new baseline or candidate implementation proof.

Required strict-validation result and exact proposal SHA are published in the
issue's planning handoff after committing these immutable artifacts. File
existence or strict syntax success does not equal independent semantic approval.
No full tests, benchmark rerun, CI dispatch, runtime patch, Apply, archive, PR,
merge or release occurred during planning.

## Review boundary / handoff

Status: **SPECIFIED / READY FOR PLAN REVIEW**, not PLAN_VALIDATED/READY FOR APPLY.
An independent reviewer must inspect the pinned commit's proposal, all three deltas,
design, tasks and baseline reclassification. Review the single civil-clock API,
complete consumer inventory, exceptional invalid-value contract and fail-open
registry/status boundaries in particular. No sub-reviewer was spawned by this
planner. After review, the coordinator records exact-revision approval/validation
and transfers the same retained worktree to a fresh Apply session. Keep #1 open
and the future budget gated; no routine owner yes/no checkpoint is pending.

## R1 planning correction after independent review

Review: [6726777384](https://github.com/rocker-code/m2t/issues/1#issuecomment-6726777384),
against `92335fb0c598c7d2043896ba01fe0e1089a344d2`, **CHANGES REQUIRED**.
Classification: **R1 VALID / MUST FIX**; addressed in planning only, pending a
new independent exact-revision review. No PLAN_VALIDATED or runtime-fix claim.

Read the full finding and decision/boundary matrix, refreshed all eight live
issue comments (#1 remains OPEN), and inspected actual `cmd_runs.sh:19–83`,
`cmd_batch.sh:193–229,467,533–641,646–678` plus existing runs/groups fixtures.
The reviewer correctly distinguishes query/mandatory batch evidence from
single-run optional telemetry. Reproduced independently in an isolated shell:

```bash
bash -c 'set -euo pipefail; m2t_run_now() { return 1; }; printf "{\"verification\":{\"verified_at\":\"%s\"}}\n" "$(m2t_run_now)"; printf "outer_status=%s\n" "$?"'
```

Output: `{"verification":{"verified_at":""}}` and `outer_status=0`.
This is proof of the failure mechanism, not execution of proposed runtime code.

| Resolution path | Artifact correction / planned proof |
|---|---|
| Scope excludes necessary local consumers | proposal Impact explicitly includes clock guards in cmd_runs.sh/cmd_batch.sh; no batch redesign |
| Hidden command-substitution failure | design D2 R1 section requires successful validated local read before printf/render/publish/assignment and explicit failure branch, including conditional contexts where errexit is disabled |
| Run telemetry versus query status | registry delta scopes fail-open to underlying single-run functional result; query requirement explicitly exits 1 without fabricated verification; tasks 2.3 and runs.bats |
| Mandatory batch evidence | added grouped-test-execution delta, design boundary table and task 2.4: initial failure no child; final failure 69 if prior success, preserve child 76 / applicable interruption 130, no newly passed terminal publication even if a later read recovers |
| Renderer/query/finalization test gaps | D4 matrix adds representative actual-renderer clock-injection and query failures, not only corrected `.070Z`; reuse runs.bats/groups.bats fixtures and existing complete gates |

Exceptions retained deliberately: an earlier valid record may survive a failed
publication but is not a fresh verified completion; missing required clock data
is not replaced by null/new fields, stale time or an invented success. Optional
run telemetry still cannot own the child result. Query command failure and
mandatory batch incompleteness are intentional existing boundaries, not blanket
fail-open behavior. Schemas/states, liveness, cleanup, clock origin and full CI
obligations remain unchanged.

Only proposal/design/tasks/planning evidence and the required registry/grouped
deltas change in this correction. Observability delta and baseline report/raw
data remain byte-for-byte unchanged; no numeric budget, runtime patch, Apply,
heavy benchmark, hosted dispatch, secret/source/DDEV access or PR operation.
Repeat strict validation/diff checks on the committed correction and publish its
exact SHA; independent review is still required before PLAN_VALIDATED.
