# Agent test guidance

## MODIFIED Requirements

### Requirement: Global skill distribution proof
The global GitHub Releases package SHALL install the M2T skill for OpenCode and Codex on the host. Instruction and package tests SHALL verify its content and installed destinations. A real fresh-session discovery and invocation claim SHALL require independent operational evidence for each agent.

#### Scenario: Package fixture
- **WHEN** installer tests use an isolated HOME and stubbed GitHub/Docker services without credentials
- **THEN** they verify updated skill content is installed for both supported agents without claiming a real agent session loaded it
- **AND** both paths reference the active release alongside the global CLI after installation and repeated update

#### Scenario: Fresh agent session
- **WHEN** anonymous installation or update and new OpenCode or Codex sessions are available
- **THEN** the acceptance record verifies each tested agent discovers the installed global skill and chooses a public `m2t` command outside the source checkout
- **AND** it marks missing agent evidence pending separately from the anonymous installation result

## ADDED Requirements

### Requirement: Public distribution recovery guidance
The distributed skill SHALL direct operators to the documented `m2t.run` install and update scripts and distinguish public distribution failures from Magento dependency failures. It SHALL preserve PATH diagnosis, user control of updates and private credential handling.

#### Scenario: Command missing or public download failed
- **WHEN** `m2t` is absent from PATH or a public package or image transfer fails
- **THEN** the skill directs the agent to check PATH, report the failed stage and point to the appropriate documented recovery or external script without requesting GitHub or GHCR credentials, running an automatic update or launching a bundled script

#### Scenario: Dependency error after installation
- **WHEN** a vendor-dependent operation reports missing Composer credentials
- **THEN** the skill directs the operator to configure the fixed HOME prerequisite and preserves the reported status and private log boundary without requesting a distribution token or inspecting credentials
