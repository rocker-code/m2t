# Spec Delta

## Purpose

Makes the same GraphQL sandbox command usable in noninteractive CI with explicit job isolation, host-accessible evidence and safe resource cleanup.

## ADDED Requirements

### Requirement: Explicit CI sandbox identity
CI SHALL be able to select a sandbox identity independent of the checkout path. Concurrent jobs or PRs SHALL NOT share mutable functional state, even when they use the same path; an existing identity SHALL be reusable only under exclusive locking and validated state.

#### Scenario: Disposable runner
- **WHEN** a job uses a new explicit sandbox identity without cached volumes or installation
- **THEN** `m2t graphql` prepares and runs the real selected test without interaction using the published image

#### Scenario: Persistent runner with compatible cache
- **WHEN** a later job on a persistent runner selects its own identity and compatible image/vendor cache
- **THEN** it reuses only validated compatible resources, not another job's mutable installation

#### Scenario: Same checkout path in concurrent jobs
- **WHEN** two jobs use the same checkout path but different identities
- **THEN** each has separate mutable resources and neither job's cleanup removes or overwrites the other's state

#### Scenario: Same identity contention
- **WHEN** two commands select the same sandbox identity concurrently
- **THEN** they serialize through the existing lock policy or the second fails as busy when `--no-wait` is requested

### Requirement: Lifecycle operations honor scope and locks
Status, reset, down and garbage collection SHALL cover functional resources without deleting integration resources or resources owned by another job. Reset SHALL document and honor the intended functional versus integration scope.

#### Scenario: Functional reset and teardown
- **WHEN** an operator resets or removes an idle functional sandbox
- **THEN** only the selected scope's state is discarded, with shared compatible dependency caches retained by default

#### Scenario: Concurrent garbage collection
- **WHEN** garbage collection or teardown encounters an active sandbox
- **THEN** it skips or waits under the relevant lock and never removes resources used by that run or a different job

### Requirement: Noninteractive job evidence and cleanup
A CI job SHALL be able to collect requested JUnit, phase timings and diagnostic logs on the host before cleaning its own resources after success or failure. Cleanup after controlled cancellation SHALL be supported where the runner executes finalization; abrupt termination SHALL have documented recovery.

#### Scenario: Successful or failed job
- **WHEN** a job succeeds, a test fails or preparation fails
- **THEN** the job retains its applicable exit status, collects available artifacts and diagnostics before removing its exclusive resources without deleting reusable caches

#### Scenario: Controlled cancellation or abrupt loss
- **WHEN** the runner performs a cancellation finalizer
- **THEN** the job's own resources are cleaned after diagnostics where possible
- **WHEN** an abrupt loss prevents finalization
- **THEN** documented status/gc recovery identifies orphaned resources without treating another active job as orphaned

### Requirement: Reproducible CI example
The repository SHALL provide a GitHub Actions example that invokes the same `m2t graphql` interface with a job-specific identity, image, artifacts and cleanup, and distinguishes cold and warm execution evidence.

#### Scenario: CI example followed on supported runner
- **WHEN** an operator follows the documented example on a Docker/Compose-capable runner
- **THEN** it shows preparation, a real GraphQL test, host-accessible JUnit/logs/timings and cleanup on applicable job outcomes without edits to the Rancho pipeline
