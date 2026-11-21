# Proposal

## Why

[`m2t doctor` misclassifies and misattributes resource observations (#52)](https://github.com/rocker-code/m2t/issues/52): a stopped instance or a residual volume in one worktree can give a different worktree the same generic `UNKNOWN`. Operators cannot distinguish what was observed from what could not be verified.

## What Changes

- Distinguish active/busy resources, observed stopped resources, possible leftovers and genuinely incomplete inventory, ownership or liveness evidence.
- Report independent global and selected-worktree conclusions. Keep uncertainty in the selected result when it cannot be safely separated; retain a failing command for genuinely inconclusive essential global checks.
- Identify the affected resource or failed probe with safe report-local references and concrete read-only next steps; never print raw resource metadata or infer cleanup eligibility.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `environment-diagnostics`: resource classification, attribution, safe explanations and summary behavior.

## Impact

Changes are limited to `cmd_doctor.sh`, focused doctor tests and directly affected doctor documentation. No new dependency, state, label changes, cleanup behavior, Magento or CI changes. #37 and #36 are completed predecessors, not work to reopen. No deferred evolution is needed.
