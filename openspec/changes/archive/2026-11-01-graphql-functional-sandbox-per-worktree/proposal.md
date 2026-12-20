# Proposal

## Why

`m2t test` isolates Magento integration tests, but cannot run real GraphQL API-functional tests: those need a separately installed Magento, an HTTP server and application services. Agents currently rely on the consumer development stack or CI's expensive one-off setup, so they cannot obtain a safe, fast, reproducible functional result from their own worktree.

## What Changes

- Add `m2t graphql` with the existing worktree/path, PHPUnit-option, JUnit, timings, noninteractive and exit-status conventions; keep `m2t test` unchanged.
- Provision a GraphQL HTTP runtime and required service(s) inside an isolated, reusable functional sandbox; prepare a clean installation automatically, synchronize edits and invalidate/update only the affected state. Use explicit project-owned test configuration/adapters for the consumer's dump/template without making them universal m2t requirements.
- Verify real HTTP readiness, fixture/data cleanup and installation integrity; fail closed or recover deterministically when state is partial, stale or contaminated. Preserve the read-only source and separation from integration and other worktrees/jobs.
- Extend status/reset/down/gc and diagnostics to include functional resources. Support an explicit CI job sandbox identity even when checkout paths coincide; include artifact collection and cleanup on disposable and persistent runners.
- Document the published-image and local-build flows, focused test guidance, a reproducible GitHub Actions example and first/repeat timing evidence without imposing an arbitrary performance budget (#1 remains separate).

## Capabilities

### New Capabilities

- `graphql-functional-execution`: CLI contract, HTTP/GraphQL test execution, diagnostics and reporting.
- `graphql-functional-sandbox`: functional installation, services, isolation, reuse, invalidation and data hygiene.
- `test-job-lifecycle`: explicit job identity, artifact/cleanup contract for noninteractive CI and shared persistent hosts.

### Modified Capabilities

None: `openspec/specs/` has no live capabilities. Existing in-flight integration lifecycle/execution changes remain untouched; the new specs explicitly preserve their behavior.

## Impact

- m2t CLI libraries and lifecycle commands, Compose topology, runner scripts/image, CLI/runner/Docker tests, README and `skills/m2t-integration-tests/SKILL.md`; a CI usage example in this repository.
- Validation project: Magento (`48a85a6` baseline; local checkout has since advanced), specifically `src/dev/tests/api-functional`, its versioned dump/template and existing GraphQL fixture test. No source modification in the test project or its pipeline is part of this change.
- Docker/Compose remains the host prerequisite; Composer credentials remain scoped to vendor preparation. New HTTP and optional Valkey consume per-sandbox resources, not host ports or production services.
