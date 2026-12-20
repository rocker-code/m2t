# Spec Delta

## ADDED Requirements

### Requirement: Agent-operated E2E handoff
The distributed skill SHALL teach an AI agent to select a project-declared adapter and scenario, use the public E2E CLI to prepare, verify, resume, restore or retire one ID and pass ready URLs to the project's executor. The workflow SHALL require no Docker inspection, prompts, manual file edits, routine log reads, continuous polling or framework-specific integration.

#### Scenario: Separate sessions
- **WHEN** one fresh agent session follows the skill to start and seed an environment and another resumes with the same worktree and ID
- **THEN** the first obtains a verified endpoint from `up` and the second recovers it through `status --json` without reseeding or losing data
- **AND** the skill directs reuse for compatible data, authorized reset for a clean scenario and confirmed scoped down when finished

#### Scenario: Preparation failure
- **WHEN** an action fails, times out or reports an unavailable endpoint
- **THEN** the agent withholds the URL from the executor, reports the structured reason and follows safe scoped guidance, preserving ambiguous resources

### Requirement: Reproducible consumer example
The documentation SHALL specify the versioned project adapter contract and demonstrate the agent driving an independent HTTP client through a complete local and CI cycle. The example SHALL separate backend readiness from client outcomes and keep the executor under consumer control.

#### Scenario: CI client fails
- **WHEN** the example runs with a job-specific ID and the client fails
- **THEN** finalization attempts cleanup only for that owned selection, retains the client failure and reports any cleanup failure separately
- **AND** the example describes safe recovery if runner loss prevents finalization
