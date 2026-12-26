## ADDED Requirements

### Requirement: Wait for a known execution without polling
The distributed skill and agent documentation SHALL teach agents to wait for the executor's native completion signal or do independent work while a known execution is healthy. Agents SHALL preserve the execution ID and next expected event across automatic reactivations.

#### Scenario: Healthy execution with automatic reactivation
- **WHEN** a long execution is still known to be active, including after one or more automatic reactivations
- **THEN** the agent continues to await the same event for the same ID without repeating investigation, querying progress via run/status, process or service-manager probes, sending count-only updates, or launching the tests again

#### Scenario: Executor without completion notification
- **WHEN** the executor cannot notify the agent of completion
- **THEN** the agent uses a bounded wait supported by that executor, or records the limitation if it cannot wait
- **AND** the agent does not substitute a sleep loop or new model turns just to check progress

### Requirement: Point-in-time diagnosis and verified completion
The distributed skill and agent documentation SHALL permit focused status lookup when an observation is justified and SHALL require confirmation of the final result, original exit code and applicable evidence integrity before declaring success.

#### Scenario: Status is requested or current evidence is unresolved
- **WHEN** the user asks for status, a reactivation has an unknown result, the execution fails, or there is a concrete sign of a stall
- **THEN** the agent can perform a point-in-time check correlated to the same execution ID
- **AND** if the execution is still active, the agent returns to waiting without claiming success

#### Scenario: Completion signal received
- **WHEN** the executor reports completion
- **THEN** the agent checks the final result, original exit code and applicable integrity for that execution before claiming success
- **AND** active or incomplete state, missing verification, or a failed original result does not establish verified success

## MODIFIED Requirements

### Requirement: Safe prerequisites and recovery
The skill SHALL assign credential discovery, Docker lifecycle and bounded recovery to M2T. It SHALL use public read-only diagnostics and scoped commands after interpreting the failure, preserve ambiguous or active resources, and SHALL NOT direct agents to read/copy/print Composer credentials or manually remove Docker resources or shared caches.

#### Scenario: Cold vendor preparation
- **WHEN** a first vendor-dependent run is preparing an image or dependencies without an error
- **THEN** the agent recognizes that operational detail is retained in a private log, uses bounded stage transitions already emitted and follows the normal waiting guidance
- **AND** it does not infer a hang from absent live output, reinstall the skill or reset the worktree

#### Scenario: Missing Composer prerequisite
- **WHEN** a vendor-dependent invocation reports absent or invalid fixed-HOME Composer authentication
- **THEN** the agent requests user configuration of the documented prerequisite without searching alternate checkouts, exporting secrets per invocation or claiming the credential's validity from doctor

#### Scenario: Timeout or possible orphan
- **WHEN** execution times out or resource ownership is uncertain
- **THEN** the agent checks the bounded result or error, its indicated private log on demand and `m2t doctor` or relevant public status, relies on bounded automatic recovery only for eligible exec resources, and does not directly remove a container, volume or cache

#### Scenario: Unit container left by SIGKILL
- **WHEN** a unit job was abruptly killed and doctor observes a possible leftover unit container
- **THEN** the agent reports that the CLI has no verified public unit-orphan cleanup command, preserves the resource and escalates exceptional operator intervention without claiming doctor proves ownership or prescribing Docker deletion as an agent action

#### Scenario: Linked unit documentation
- **WHEN** the agent follows the skill's README link for unit permissions, credentials or `/src` visibility
- **THEN** the linked unit-SIGKILL guidance does not direct an agent to inspect Docker internals or manually remove a container or volume, and preserves the exceptional operator-escalation path

#### Scenario: Scoped state reset
- **WHEN** diagnostics establish a broken instance or sandbox and the user has authorized discarding its state
- **THEN** the agent may use the documented scoped public reset/down for the selected worktree, without deleting a different worker's instance or shared caches
