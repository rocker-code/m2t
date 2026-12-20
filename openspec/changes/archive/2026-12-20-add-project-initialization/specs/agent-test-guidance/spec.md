# Spec Delta

## ADDED Requirements

### Requirement: Agent initialization and migration
The distributed skill and public guides SHALL teach agents to use the installed `m2t init --json` only with permission to create project files, interpret suite availability and use configured test commands. They SHALL explain the breaking migration, custom source selection, review and versioning of test-only inputs, and the distinction between initialization and execution.

#### Scenario: Agent encounters an uninitialized project
- **WHEN** a test reports `project_not_initialized`
- **THEN** an authorized agent targets the intended checkout explicitly when necessary, runs init and checks the requested capability before retrying
- **AND** an agent without write authority reports the prerequisite without modifying the checkout

#### Scenario: Ambiguous application or missing fixture
- **WHEN** the CLI reports multiple installations or a missing dump
- **THEN** guidance directs agents to obtain the intended root or reviewed test input without guessing, reading runtime credentials or treating a successful init as a test result

#### Scenario: Previously configured consumer
- **WHEN** a project has custom suite files and old GraphQL invocations
- **THEN** guidance shows explicit source selection, removing retired selectors, reviewing dump compatibility and using the same versioned files in CI and other worktrees
- **AND** it preserves the explicit E2E adapter workflow and independent PHP preflight
