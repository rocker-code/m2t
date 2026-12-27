# Spec Delta

## MODIFIED Requirements

### Requirement: Public distribution recovery guidance
The distributed skill and README SHALL direct operators to the documented `m2t.run` install and update scripts and distinguish public distribution failures from Magento dependency failures. They SHALL preserve PATH diagnosis, user control of updates and private credential handling. README setup SHALL present separately copyable installation and update prompts for OpenCode and Codex before the terminal alternatives.

#### Scenario: Install request
- **WHEN** the agent follows the install prompt pointing to `https://github.com/rocker-code/m2t/blob/main/README.md`
- **THEN** it checks PATH and the per-user command first, reports an existing version without updating, and asks permission before installing if absent
- **AND** if the executable conflicts with the managed installation or its version cannot be established, it reports the uncertainty and recovery step without replacing anything

#### Scenario: Explicit update and result
- **WHEN** the user requests the update prompt's latest approved stable release
- **THEN** the agent follows the same README, reports the previous and resulting versions or the blocking stage and next action
- **AND** for either install or update it requires successful completion of this action, the expected version associated with the active executable and working `m2t --help` before claiming success

#### Scenario: Optional project work
- **WHEN** either setup prompt is used
- **THEN** configuration and a first unit test remain separate optional steps, with permission required before creating project files

#### Scenario: Command missing or public download failed
- **WHEN** `m2t` is absent from PATH or a public package or image transfer fails
- **THEN** the skill directs the agent to check PATH, report the failed stage and point to the appropriate documented recovery or external script without requesting GitHub or GHCR credentials, running an automatic update or launching a bundled script

#### Scenario: Dependency error after installation
- **WHEN** a vendor-dependent operation reports missing Composer credentials
- **THEN** the skill directs the operator to configure the fixed HOME prerequisite and preserves the reported status and private log boundary without requesting a distribution token or inspecting credentials
