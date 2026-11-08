# Proposal

## Why

Issue [#1](https://github.com/rocker-code/m2t/issues/1) cannot calibrate a budget
from untrustworthy instrumentation: uutils `date` 0.12.0 misformats fractional
leading zeros with `%3N`, reproducing a negative interval while time advances.
Correcting this prerequisite is independent of choosing a performance limit;
the original event attribution remains probable, not proven.

## What Changes

- Centralize shell millisecond reads using full nanosecond output followed by
  explicit truncation, for host and runner durations and UTC registry timestamps.
- Preserve civil-clock semantics, all phase boundaries, valid TSV formatting,
  run/batch v1 schemas, original statuses, streams, EXIT behavior and cleanup.
- Represent backwards or unreadable measurements truthfully, never clamp or
  silently substitute a successful duration; preserve benchmark rejection.
- Add cheap deterministic coverage of the reproduced defect and affected wiring.
- Reclassify existing baseline evidence without modifying raw observations.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `test-run-observability`: accurate millisecond conversion and explicit invalid
  measurement behavior across sequential timings and live stage/readiness output.
- `test-run-registry`: accurate UTC fractions and epoch-derived duration fields,
  preserving existing v1 consumers and fail-open run telemetry boundaries;
  queries explicitly reject unavailable verification timestamps.
- `grouped-test-execution`: guard batch clock reads before rendering/publication,
  retaining mandatory evidence failure and original child/interruption precedence.

## Impact

Bounded implementation targets are `common.sh`, `cmd_graphql.sh`, `instance.sh`,
`run_registry.sh`, and local UTC failure guards in `cmd_runs.sh`/`cmd_batch.sh`
under `skills/m2t-integration-tests/scripts/lib/`, their
existing CLI/runner Bats suites, benchmark report unit tests, and documentation.
The runner already copies common.sh; no new runtime dependency is required.
Do not edit historical archived changes or unrelated active changes.

Non-goals: numeric budgets/tolerances, CI limits or workflow changes, speedup
claims, new monotonic-clock platform requirements, OPcache, sandbox reuse,
cleanup/locking policies, host clock settings, consumer repositories, paid runs
or heavy Magento benchmarks. This prerequisite alone does not close #1. Reuse
the same issue branch and eventual PR; archive only after implementation proof.
