# Spec Delta

## ADDED Requirements

### Requirement: Selective removal of a completed execution's disposable helper
M2T SHALL retain private attribution from a project-bound disposable `exec-tool` to its public execution ID beyond ordinary finalization. `gc selected --remove-exec` SHALL remove only that verified inactive container by immutable ID under invocation and environment locks, without force, signaling or volume deletion. Normal auto-removal, original exit status, private output and bounded orphan-volume recovery SHALL continue independently.

#### Scenario: Inactive launch residue
- **WHEN** a completed project execution using explicit write or Git access or a terminal leaves its verified helper in `created` or `exited` with no live process
- **THEN** confirmation rechecks the exact project, namespace, daemon, invocation, disposable role, container ID and inactivity, removes that container and verifies absence
- **AND** the execution log, outcome and volume recovery evidence remain available

#### Scenario: No container remains
- **WHEN** auto-removal or a prior collection removed the attributed helper and the original Docker server confirms its absence without conflicting candidates
- **THEN** the result is `absent` and no other container is selected

#### Scenario: No safe attribution
- **WHEN** an ID refers to a persistent execution, a project-independent PHP version preflight, incomplete or legacy metadata, a different daemon, a replacement or contradictory ownership
- **THEN** M2T preserves resources and reports the reason; a matching name, prefix or label alone cannot authorize removal

#### Scenario: Producer or helper still active
- **WHEN** an invocation is still locked, the helper is running, paused or restarting, or process state is uncertain
- **THEN** M2T leaves the container and its references untouched, even if the delivery has completed
