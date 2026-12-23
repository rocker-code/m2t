# Spec Delta

## MODIFIED Requirements

### Requirement: Agent initialization and migration
The distributed skill and public guides SHALL teach agents to use the installed `m2t init --json` only with permission to create project files, interpret suite availability and use configured test commands. They SHALL explain the two generated files, native Magento paths, custom source selection, review and versioning of test-only inputs, and the distinction between initialization and execution.

#### Scenario: Agent encounters an uninitialized project
- **WHEN** a test reports `project_not_initialized`
- **THEN** an authorized agent targets the intended checkout explicitly when necessary, runs init and checks the requested capability before retrying
- **AND** an agent without write authority reports the prerequisite without modifying the checkout

#### Scenario: Ambiguous application or missing fixture
- **WHEN** the CLI reports multiple installations or a missing dump
- **THEN** guidance directs agents to obtain the intended root or reviewed test input without guessing, reading runtime credentials or treating a successful init as a test result
- **AND** a missing GraphQL dump alone does not prevent selecting unit or integration tests

#### Scenario: Previously configured consumer
- **WHEN** a worktree has explicit custom suite files or an invocation uses a retired GraphQL selector
- **THEN** guidance shows how to preserve and select those files, avoid retired selectors and use the same reviewed configuration and compatible synthetic data in CI and other worktrees
- **AND** it preserves the explicit E2E adapter workflow and independent PHP preflight

#### Scenario: Reviewing a fresh initialization
- **WHEN** an agent prepares a project with standard Magento test sources
- **THEN** guidance identifies `.m2t/config.json` and `.m2t/templates/env.php.template` as the only generated files to review for versioning, with no required `dev/tests` copies
- **AND** it distinguishes authorized worktree path edits from one-run overrides and explains GraphQL tracking, restoring the fixed key and supplying a compatible synthetic dump without printing key material or committing without permission
