## MODIFIED Requirements

### Requirement: Agent-operated E2E handoff
The distributed skill SHALL teach an AI agent to select a project-declared adapter and scenario, use the public E2E CLI to prepare, verify, resume, restore or retire one ID and pass ready URLs to the project's executor. The workflow SHALL require no Docker inspection, prompts, manual file edits, routine log reads, continuous polling or framework-specific integration. The skill and E2E guide SHALL be written in English and explain application selection and recovery after a root change.

#### Scenario: Separate sessions
- **WHEN** one fresh agent session follows the skill to start and seed an environment and another resumes with the same worktree and ID
- **THEN** the first obtains a verified endpoint from `up` and the second recovers it through `status --json` without reseeding or losing data
- **AND** the skill directs reuse for compatible data, authorized reset for a clean scenario and confirmed scoped down when finished

#### Scenario: Preparation failure
- **WHEN** an action fails, times out or reports an unavailable endpoint
- **THEN** the agent withholds the URL from the executor, reports the structured reason and follows safe scoped guidance, preserving ambiguous resources

#### Scenario: Configured and conventional projects
- **WHEN** an agent consults the English skill or English E2E guide for Magento at `.`, `shop/web` or unconfigured `src/`
- **THEN** examples target the Git worktree with the same public CLI, explain the top-level configuration and distinguish Magento files from the project adapter, its scenarios and its optional dump and template
- **AND** the agent can prepare a fresh installation without `init`, PHPUnit or functional GraphQL inputs and hands off URLs only for a verified successful JSON v1 result

#### Scenario: Selection failure and recovery
- **WHEN** a configured root is invalid, a sandbox ID is incompatible or an unexpected failure occurs
- **THEN** guidance explains how to interpret the exit status, stable error code and English corrective action, withhold both URLs and preserve existing data
- **AND** for a changed root it describes using a fresh ID or previewing the original target and obtaining authorization for exact removal, even if the preview reports incompatible inputs
- **AND** the agent preserves busy or ambiguously owned resources and never uses reset to switch applications
