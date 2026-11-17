# Spec Delta

## MODIFIED Requirements

### Requirement: Safe prerequisites and recovery
The skill SHALL assign credential discovery, Docker lifecycle and bounded recovery to M2T. It SHALL use public read-only diagnostics and scoped commands after interpreting the failure, preserve ambiguous or active resources, and SHALL NOT direct agents to read/copy/print Composer credentials or manually remove Docker resources or shared caches.

#### Scenario: Cold vendor preparation
- **WHEN** a first vendor-dependent run is preparing an image or dependencies without an error
- **THEN** the agent recognizes that operational detail is retained in a private log, uses bounded stage transitions or read-only run/status information when available, and does not infer a hang from absent live output, reinstall the skill or reset the worktree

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

### Requirement: Preserve test outcomes and access boundaries
The skill SHALL retain the existing selection, bounded summary/error and private operational-log contract for integration, GraphQL and unit tests, hooks, generic exec, durable run evidence and explicit source/Git access. It SHALL distinguish tests that ran and failed from preparation/diagnostic failures without routinely reading successful logs, suppressing available failure evidence or rewriting exit codes. It SHALL NOT instruct a verbose or live-streaming operational mode.

#### Scenario: PHPUnit fails
- **WHEN** a selected test runs and fails
- **THEN** the agent preserves the original status and requested JUnit, inspects the failure's accessible private log as needed, and does not reinterpret the summary as proof of success or demand raw PHPUnit output on the caller stream

#### Scenario: Environment fails before PHPUnit
- **WHEN** m2t reports a prerequisite, service or selection error before tests execute
- **THEN** the agent reports that no test passed, retains the actual status, stage and accessible log path or explicit log-unavailable indication, and uses public diagnostics without treating a partial log as complete evidence

#### Scenario: Successful execution
- **WHEN** `test`, `graphql`, `unit` or `exec` succeeds with a bounded result
- **THEN** the agent does not automatically read the complete operational log, infer missing detail from silence or request a verbose or live-streaming mode

#### Scenario: Distinct evidence stores
- **WHEN** the agent needs run metadata or a failure transcript
- **THEN** it uses `runs show <id> --json` and `runs verify <id>` only for integration/GraphQL, and accesses the indicated private execution log/receipt for unit/exec, without treating the latter as `m2t.run` records or exporting sensitive logs by default

#### Scenario: Tool needs source or Git mutation
- **WHEN** an agent selects a tool requiring access to original files or Git metadata
- **THEN** it explains the default disposable-copy isolation and grants `--write` and/or `--git` only by explicit intent, preserving hooks and worktree-safety rules
