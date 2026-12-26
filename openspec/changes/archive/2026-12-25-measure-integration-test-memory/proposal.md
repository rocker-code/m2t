# Proposal

## Why

The main PHPUnit process's memory limit and peak help diagnose exhaustion, but do not show which integration tests coincided with growth. Issue [#69](https://github.com/rocker-code/m2t/issues/69) requests that detail on demand, with usable evidence even when a run is interrupted.

## What Changes

- Add `m2t test --test-memory` for a single integration invocation. Keep this measurement off by default.
- Record each measured test's before and after PHP allocation in bytes and the signed difference, using samples from the process that executed it. Explicitly identify missing samples where a test is known.
- Keep observations in the existing private host run log as they arrive and provide a bounded ranking of the largest positive deltas. Preserve available records if the run does not finish.
- Preserve normal execution, isolation, test results, reports and exit codes. Keep the existing run-level memory diagnosis independent.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `test-run-observability`: Add opt-in per-test allocation measurement and partial host evidence for direct integration runs.

## Impact

Touches the integration CLI and runner, the PHPUnit event integration and private host run log, and user guidance. Batch runs, GraphQL, unit and exec are outside this opt-in.
