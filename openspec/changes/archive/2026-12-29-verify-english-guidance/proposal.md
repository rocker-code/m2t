# Proposal

## Why

[Issue #98](https://github.com/rocker-code/m2t/issues/98) identifies stale release and cleanup instructions across languages and four missing Wiki pages. Readers need accurate English guidance that distinguishes available releases from checkout behavior.

## What Changes

- Verify tracked project text against current, release-specific or historical evidence before correcting and translating it. Default project prose and new issues to English.
- Reconcile and publish the English Wiki, preserve old entry points and verify the live result separately from the main merge.
- Align skill examples, workflow summaries, reports, tests and site links while retaining all 16 localized experiences.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `agent-test-guidance`: require English in both the distributed skill and E2E guide while preserving the agent handoff contract.

## Impact

Repository documentation, OpenSpec records, human-facing strings, generated pages and their consumers change together. Wiki publication requires separate access. No runtime, machine contract, dependency, release policy or locale changes.
