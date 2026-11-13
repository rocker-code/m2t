# agent-test-guidance Specification

## Purpose

Guide CLI agents through the published M2T commands for testing and diagnosis while preserving project isolation, privacy, native results and the limits of installation evidence.

## Requirements

### Requirement: Public CLI is the normal agent entry point
The distributed skill SHALL direct agents to invoke `m2t` from the configured PATH, with a global `--worktree` only when the target differs from the current selected checkout, and SHALL NOT prescribe a skill-relative launcher fallback or reinstall as a response to a slow first run.

#### Scenario: Agent preflight from current directory
- **WHEN** an agent in or outside a Magento checkout requests an independent PHP version preflight
- **THEN** it selects exactly `m2t exec -- php -v` without a supplied project selector or vendor-credential preparation

#### Scenario: Different checkout selected
- **WHEN** the intended project is not the current worktree and a project-dependent operation is requested
- **THEN** the agent supplies `m2t --worktree <target> <operation>` and does not silently run against its own checkout

#### Scenario: Command unavailable
- **WHEN** `m2t` cannot be resolved from PATH
- **THEN** the skill directs installation/PATH diagnosis through the documented global distribution rather than running a skill-relative script or modifying the consumer checkout

### Requirement: Safe prerequisites and recovery
The skill SHALL assign credential discovery, Docker lifecycle and bounded recovery to M2T. It SHALL use public read-only diagnostics and scoped commands after interpreting the failure, preserve ambiguous or active resources, and SHALL NOT direct agents to read/copy/print Composer credentials or manually remove Docker resources or shared caches.

#### Scenario: Cold vendor preparation
- **WHEN** a first vendor-dependent run is preparing an image or dependencies without an error
- **THEN** the agent waits for phase/progress evidence rather than diagnosing the startup as a hang, reinstalling the skill or resetting the worktree

#### Scenario: Missing Composer prerequisite
- **WHEN** a vendor-dependent invocation reports absent or invalid fixed-HOME Composer authentication
- **THEN** the agent requests user configuration of the documented prerequisite without searching alternate checkouts, exporting secrets per invocation or claiming the credential's validity from doctor

#### Scenario: Timeout or possible orphan
- **WHEN** execution times out or resource ownership is uncertain
- **THEN** the agent checks native output and `m2t doctor` or relevant public status, invokes bounded automatic recovery only for eligible exec resources, and does not directly remove a container, volume or cache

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
The skill SHALL retain the existing selection, default live progress and native result contract for integration, GraphQL and unit tests, hooks, generic exec, durable run evidence and explicit source/Git access. It SHALL distinguish tests that ran and failed from preparation/diagnostic failures without suppressing logs or rewriting exit codes.

#### Scenario: PHPUnit fails
- **WHEN** a selected test runs and fails
- **THEN** the agent preserves the native failure output, JUnit when requested, and actual status; it does not reinterpret failure as an infrastructure problem or report success

#### Scenario: Environment fails before PHPUnit
- **WHEN** m2t reports a prerequisite, service or selection error before tests execute
- **THEN** the agent reports that no test passed, uses the public diagnostic and retains the error status and detailed output

#### Scenario: Tool needs source or Git mutation
- **WHEN** an agent selects a tool requiring access to original files or Git metadata
- **THEN** it explains the default disposable-copy isolation and grants `--write` and/or `--git` only by explicit intent, preserving hooks and worktree-safety rules

### Requirement: Global skill distribution proof
The skill SHALL be included in the existing global installation/update package for OpenCode and Codex; instruction and package tests SHALL verify its content and installed destinations. A real fresh-session discovery and invocation claim SHALL require independent operational evidence, not stubbed filesystem tests.

#### Scenario: Package fixture
- **WHEN** installer tests use an isolated HOME and stubbed GitHub/Docker services
- **THEN** they verify updated skill content is installed for both supported agents without claiming a real agent session loaded it

#### Scenario: Fresh agent session
- **WHEN** authenticated installation/update and new OpenCode/Codex sessions are available
- **THEN** the acceptance record verifies agents discover the global skill and choose a public `m2t` command, or marks that operational proof pending with its #31 dependency
