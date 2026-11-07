# Proposal

## Why

Issue [#15](https://github.com/rocker-code/m2t/issues/15) needs reproducible, recoverable local integration batches instead of manually copying commands and summing reports. The prerequisite persistent registry [#12 / PR #20](https://github.com/rocker-code/m2t/pull/20) is now merged at `b682105e13499c194fff724fcee1ffe209afc707`, so individual execution evidence can be reused without pretending that one green group proves an entire suite.

## What Changes

- Add opt-in `m2t test --manifest <project-json> [--resume <batch-id>]` with an independent intended selection and ordered file groups, resolved and checked before execution. Existing path-based calls remain unchanged.
- Run integration groups sequentially through the existing test path and instance lock; stop after the first unsuccessful or unverifiable group and explicitly retain remaining work.
- Persist a separate versioned batch ledger, selection receipt, individual run references and attributable reports outside the instance. Summarize tests, assertions, failures, errors, skips, missing reports, unobserved files and interruptions without double counting.
- Resume only after validating source/configuration/effective environment equivalence and integrity of completed evidence. Fail closed for reuse, not for the existing single-run telemetry path.
- Document the manifest, status/exit contract, retention, isolation and recovery; prove selection and totals against equivalent simple runs and measure additional overhead without promising speedup.

## Capabilities

### New Capabilities

- `grouped-test-execution`: explicit selection partitioning, sequential integration orchestration, durable aggregate evidence and equivalent-input resume.

### Modified Capabilities

None. `m2t.run` v1, its three expected artifacts, state meanings, fail-open telemetry and public query/export/retention behavior remain intact. Batch metadata uses its own schema and namespace; child runs remain ordinary integration runs.

## Impact

Expected implementation areas: `skills/m2t-integration-tests/scripts/lib/{cmd_test,cli}.sh`, new batch helpers, minimal runner selection-receipt/report helper, existing runner entry point, CLI/runner Bats and controlled PHPUnit fixtures, `README.md`, `README.en.md`, `skills/m2t-integration-tests/SKILL.md` and batch contract documentation. No new host PHP/Composer/Python/jq dependency; PHP parsing runs in the existing runner image.

Non-goals: grouped GraphQL, project risk selection or consumer pipeline changes, new parallelism, suite reduction, Magento fixture/cleanup changes, CI gate changes, #1 performance budget, release/deploy/merge. The integration-only entry follows #15's integration incident, `cmd_test.sh` evidence and suggested CLI tests; GraphQL contracts from #11–#14 remain regression obligations, not a new grouped functional feature. [my-ai-skills #33](https://github.com/rocker-code/my-ai-skills/issues/33) is read-only procedural context, not a dependency to execute or edit.

See `design.md` for decisions/contracts and the AC1–6/T1–5 risk/evidence matrix. This is planning only: independent exact-revision review is required before `PLAN_VALIDATED` or a fresh Apply session.
