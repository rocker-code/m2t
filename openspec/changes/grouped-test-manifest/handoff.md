# Planning handoff — issue15

## Gate and scope

**SPECIFIED / READY FOR PLAN REVIEW.** No PLAN_VALIDATED or READY FOR APPLY assertion: a fresh independent reviewer must inspect the published proposal commit, rerun official strict validation and record exact-revision approval before fresh Apply. No owner approval checkpoint is needed for the routine decisions; no blocking material question was found.

Only this OpenSpec change was authored. No runtime, test implementation, consumer, CI, release/deploy/merge or original Rancho/DDEV changes; no runtime tests/benchmarks executed. All tasks remain unchecked. Planning validation is official OpenSpec strict validation plus documentation/diff inspection, not proof of the future feature.

## Checkout

- Repository: `rocker-code/m2t`, issue https://github.com/rocker-code/m2t/issues/15.
- Worktree: `/home/beto/Projetos/m2t-worktrees/issue-15-grouped-tests`.
- Branch: `issue-15-grouped-tests`; base `b682105e13499c194fff724fcee1ffe209afc707`.
- Change: `openspec/changes/grouped-test-manifest/` (`proposal.md`, `design.md`, `specs/grouped-test-execution/spec.md`, `tasks.md`, this handoff and CLI-generated `.openspec.yaml`).
- No previous issue15 plan/remote branch/PR identified; do not duplicate. Keep the existing issue checkout for review/fresh Apply after ownership transfer. Primary main stays old and untouched.
- Proposal SHA is the published commit containing these artifacts, pinned in the issue15 planning comment and local worktree registry. This avoids a self-referential commit hash inside its own content.

## Decisions and evidence

`design.md` D1–D7 freezes proposed manifest/schema/selection/status/aggregate/resume/isolation contracts, not delivered behavior. Matrix maps AC1–6/T1–5 to proportional CLI, controlled PHPUnit and minimal real integration-boundary proof, preserving all #11–#14 regressions and full CI. D8 freezes the **delivered** #12 child contract against merge `b682105`, with final audit/merge/kaizen links. D9 records issue audit/exploration/ready, architecture and CI-performance diagnosis, with no measured speed benefit.

Key choices: integration-only `test --manifest` extension; independent selected list and exact ordered partition; file/glob-only grammar and narrow shared filter options; batch-wide instance lock; separate `m2t.batch` v1 namespace without changing `m2t.run` v1; selected vs submitted vs JUnit-reported files; explicit missing/partial/skips; fail-fast and original child-exit precedence; immutable attempt evidence and all-or-nothing equivalence rejection; no automatic pruning/export/new parallelism. Conservative file attribution may mark a filtered file incomplete—never infer it ran.

Live producer evidence: https://github.com/rocker-code/m2t/pull/20#issuecomment-6709621921 and https://github.com/rocker-code/m2t/pull/20#issuecomment-6709636373; #12 closed, kaizen https://github.com/rocker-code/m2t/issues/12#issuecomment-6709644127. Consumer my-ai-skills#33 inspected read-only; not modified or executed. Historical issue19 dependency snapshots were reconciled, not treated as current delivery status.

## Tool limitations and next action

Installed official OpenSpec1.16.1 skills/command definitions and CLI scaffold/status/instructions/validate were used. `/opsx-explore` and `/opsx-propose` are agent workflows, not shell executables or available tool endpoints here; no fake slash shell invocation is claimed. Automated implementation verification is unavailable in that CLI and remains NOT RUN. Old gh2.46 lacks `--slurp`, so consolidated workflow metrics are unavailable; no protocol/workflow repair was attempted. `workflow-status` falsely associates dependency PR20 with #15 and infers DONE; do not use that heuristic as delivery evidence.

Next: independent exact-SHA plan review; resolve any valid findings as docs-only on this branch, republish/revalidate if changed, then coordinator records PLAN_VALIDATED and grants the fresh Apply writer reservation. Apply must recheck latest issue comments, trusted main policy, #12 contract freeze and registry ownership. Runtime tools run through Docker; real boundary source/sandbox isolation, already-authorized local test input and full CI/overhead sample prerequisites are detailed in `design.md`. Preserve worktree and evidence; no cleanup until issue delivery qualifies under WORKTREES.
