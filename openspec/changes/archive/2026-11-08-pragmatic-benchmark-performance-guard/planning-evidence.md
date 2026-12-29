# Planning evidence and review handoff

## Source of truth and material scope change

- Issue: https://github.com/rocker-code/m2t/issues/1 (OPEN); entire body and all comments refreshed, not comments alone. Owner edited scope at **2026-11-08T22:38:05Z**, then coordination confirmed in https://github.com/rocker-code/m2t/issues/1#issuecomment-6728150314. The revised body calls for a pragmatic performance budget using what is available today (English paraphrase).
- This decision supersedes the capture/cohort prerequisite in comment 6728083387. Exact CPU/service identities, fixed pools, identical allocations, advanced statistics and additional collection are OUT OF SCOPE, not missing approval gates.
- Before this steering arrived, this session scaffolded and drafted `reproducible-benchmark-environment` only. Those **own uncommitted** proposal/design/spec drafts and CLI metadata were moved intact to private `/tmp/opencode/issue1-environment-superseded-draft` for context, not destroyed or archived as delivered. They are not an active change, not approved, not an implementation prerequisite and not included in this proposal. No other writer's work was overwritten.
- No existing active change fits the simplified guard. Earlier benchmark-phase/OPcache/worktree changes and archived clock prerequisite were inspected and not duplicated. New change `pragmatic-benchmark-performance-guard` owns the guard, not advanced capture.

## Checkout / base / ownership

Reused `/home/beto/Projetos/m2t-worktrees/issue-1-performance-budget`, branch `issue-1-performance-budget`, exclusive registry owner `planner-issue1-environment-identity` (label retained during the scope redirect). Starting HEAD `5628e5a79abf07df257b7bac6f1cb44206372cb0`, clean. Primary `/home/beto/Projetos/m2t` at old local main was not checked out or changed.

`git fetch origin` refreshed main to `9c20c01d18867b64617f2994551354af44c185a3`; authorized normal merge (no rebase/force/reset) produced `972ff070a1b1f37c15aa6fbcc25782880710678a`, preserving report head 5628e5a and delivered runtime 3655d40. PR #22 is merged; open-PR live inventory returned `[]`. No PR is created by planning. No baseline files are edited by this proposal.

## Audit / diagnosis / official exploration / readiness

Loaded and applied implement-issue, issue-audit, ci-performance-audit (diagnosis), optimize-ci (planning lens), issue-explore, official openspec-explore and openspec-propose skills, openspec-workflow, issue-ready and architecture-audit. Read canonical AGENTS and AI_WORKFLOW/GITHUB_CONVENTIONS/REVIEW_POLICY/TEST_STRATEGY/CI_PERFORMANCE/WORKTREES protocols. No spawned reviewer or simulated slash-command executable. Official slash workflows are the installed skills, with actual supported CLI scaffold/status/instructions/strict commands below.

Memory was queried for benchmark environment and performance budget before architecture; results were historical context, not authority or approval. Current owner/body/code supersede historical restrictions on advanced calibration. No memory page was written.

**issue-audit — READY FOR EXPLORE (simplified scope):** observed report-only gap remains in run.py; no slow guard exists. Delivered clock correction and reports establish usable operational observations. Known sample/hardware/cache uncertainty is expressly accepted by latest owner scope; no new cross-repository contract, sensitive access or pool decision is required. Tests T1–T5 are cheap parser/evaluator/orchestration boundaries, not Magento measurements.

**ci-performance-audit — DIAGNOSED:** existing obligations are functional first/repeat, two-test scenario, bootstrap/OPcache, timing/JUnit, native status, upload and cleanup. Reference repeat values: 19.170/22.565/21.249 s from attempts 1 of runs 42528505540/42528920203/42529275805. Different hardware and image preparation are disclosed. No optimization/savings, compatible-cohort or statistical certification is claimed. Optimize-ci supplies preservation and cost limits only; this is a guard, not a speed experiment.

**official openspec-explore + issue-explore — READY FOR PROPOSAL:** refreshed owner body after steering, traced existing run.py/report_test.py/workflow/image/vendor/Compose and relevant live observability/snapshot specs. The second exploration after approved scope change confirms one repeat metric with independent functional/report checks; no environment collector is necessary. Configured fixture/mode matching and visible threshold are ordinary bounded technical choices derived from existing scenario/evidence, not owner-interface questions. Existing M2T CLI/service overrides and registry schemas remain unchanged.

**issue-ready — READY FOR PROPOSAL:**

| Definition of Ready item | Evidence / result |
|---|---|
| Objective, observable behavior, scope/non-goals | Current body + proposal; T1–T5 mapped in design; PASS |
| Current implementation/native reuse | Existing fixed benchmark/phase/metadata/status/always steps; PASS |
| Rules, authorization and state | Versioned threshold; existing manual trigger/cost restrictions; explicit outcomes; PASS |
| API/data/error/compatibility contract | New additive budget artifact only, strict invalid evidence and precedence; PASS |
| Security/business/locale boundaries | No new credentials/auth/domain rules; English machine statuses, existing summary conventions; N/A business auth change |
| Cross-repository dependencies | None: fixture is existing test specimen, not producer implementation; N/A contract-handoff |
| Edge cases/migration/rollback | Design D3–D7 and matrix; no registry/data migration; PASS |
| Tests/acceptance/approved decisions | Full simplified AC1–6 and T1–5, latest body decision recognized; PASS |
| Blocking questions | None; independent semantic plan review pending, not owner approval or new calibration |

## Evidence inventory and preservation map

| Obligation | Previous proof | Proposed proof | Remaining limitation |
|---|---|---|---|
| Scenario/OPcache/bootstrap | Existing five Python tests; six valid hosted native commands | Retain tests and add fixed-policy match/validity assertions | Current metadata is basic, deliberately no exact hardware/service capture |
| Within/over/invalid budget | No guard | Pure decimal evaluator + actual wrapper fixtures T1–T3 | Operational threshold, no false-positive guarantee |
| Native failure/status | Existing wrapper records child before report handling but malformed parsing can obscure attribution | T4 captures exact status first and separates secondary report failures | Unknown phase attribution stays explicit command_failure |
| Logs/JUnit/TSV/summary | Native reports + existing finally/always steps | Earlier finally + additive budget.json, independent artifact writes, T5 | Unwritable storage fails; cannot promise files physically written |
| Isolation/cleanup/CI | Existing workflow, full Bats/Python/ShellCheck/smoke/no-port checks | Same commands/checks, no bypass; static always invariants + synthetic failure integration | Hosted execution NOT RUN, not needed for deterministic logic |
| Historical baseline integrity | Reports at 5628e5a and earlier local documentation/raw artifacts | Byte-identical preservation and link from future policy doc | Mixed hardware and local timing/pressure caveats remain historical truth |

## Official CLI / commands actually used

OpenSpec **1.16.1**. `openspec list --json` returned a resolved nearest repository root and three preexisting active changes, none this guard. `openspec list --specs --json` enumerated existing capabilities; relevant live observability and snapshot specs were read in full. `openspec context --json` resolved the same repository; config is spec-driven with no active context/rules overrides.

- `openspec new change reproducible-benchmark-environment` scaffolded the now-superseded private draft before steering; this was not implemented or marked approved.
- `openspec new change pragmatic-benchmark-performance-guard` created the current official scaffold.
- `openspec status --change pragmatic-benchmark-performance-guard --json` and `openspec instructions proposal|specs|design|tasks --change pragmatic-benchmark-performance-guard --json` were run in dependency order, with proposal/spec/design read back before dependent artifacts. No hand-made change metadata or fake Apply.
- `gh issue view 1 --repo rocker-code/m2t --comments --json ...` and later complete `--json body,updatedAt,state,comments` plus plain-body read refreshed all discussion including owner body edit. `.ai-workflow/scripts/issue-context 1 --repo rocker-code/m2t` refreshed machine context; `gh pr list --state open` returned none. Prior workflow-status #1 substring matches to unrelated merged #15/#21 are not delivery evidence; #1 remains OPEN.
- `sha256sum tests/benchmark/EnvironmentTest.php` confirmed configured scenario digest in D2.
- Strict validation and diff-check results are pinned in the publishing issue comment for the exact proposal SHA; structural PASS alone is not semantic independent approval.

No implementation, Apply, runtime/workflow patch, heavy tests, dispatch, billing/API/add-on change, archive, PR, merge of an implementation, issue closure or original checkout/DDEV access occurred. Only origin/main's already-delivered content was incorporated in the feature branch by normal merge. Automated implementation verifier and candidate tests are **NOT RUN** (no candidate, CLI 1.16.1 has no implementation-verifier command). Manual requirement → plan → future test matrix is in design, not misrepresented as executed proof.

## Review / handoff gate

State: **SPECIFIED / READY FOR PLAN REVIEW**, not PLAN_VALIDATED. Independent reviewer must examine exact committed artifacts, especially D2 margin choice, D3 fixed-policy matching, D4 validation, D5 failure precedence/partial evidence and D6 always-upload/cleanup. Proposed threshold is visible and reasoned, still subject to this agent-owned quality review. No routine owner question is needed. Once review/strict gates pass, coordinator records PLAN_VALIDATED and transfers the same checkout to fresh Apply; do not implement in this session.

At closeout registry is atomically returned to HANDOFF owner null with exact proposal SHA, artifacts, publishing comment and next review action, preserving historical baseline/PR22 fields. Retain the worktree: issue incomplete and proposal work undelivered. No cleanup of clones/caches/evidence. Prior three-run cap remains exhausted; no additional hosted collection or paid workflow is authorized by this plan or by the owner scope simplification.
