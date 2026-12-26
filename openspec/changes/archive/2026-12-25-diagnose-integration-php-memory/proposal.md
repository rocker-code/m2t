## Why

[Issue #68](https://github.com/rocker-code/m2t/issues/68): an integration failure's exit code cannot tell an agent whether the PHPUnit process exhausted PHP's configured memory limit. The runner default or a separate PHP process cannot establish the effective limit or peak of the failing execution.

## What Changes

- Observe the effective PHP limit and available PHP allocation peak in the main PHPUnit process for single-run `m2t test`, including runtime overrides.
- Add a short memory diagnostic to the existing bounded stderr result. Report unavailable measurements explicitly and identify PHP memory-limit exhaustion only with attributable evidence from that invocation.
- Preserve native output and errors in the private log, the existing result status and log reference, and JUnit, timings and runtime lifecycle behavior.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `test-run-observability`: Add process-local PHP memory measurements and evidence-based diagnosis to single integration runs.

## Impact

Integration runner launch and existing prepend, host result assembly and affected runner/CLI tests. No new public flag, report or registry field; unit, GraphQL, batch and standalone tool behavior are outside this change.
