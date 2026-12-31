# Spec Delta

## MODIFIED Requirements

### Requirement: Global skill distribution proof
New global GitHub Releases packages SHALL install `m2t-setup` and `m2t-integration-tests` for OpenCode and Codex on the host. Instruction and package tests SHALL verify their content and installed destinations. A real fresh-session discovery and invocation claim SHALL require independent operational evidence for each agent and installation path exercised.

#### Scenario: Package fixture
- **WHEN** installer tests use an isolated HOME and stubbed GitHub/Docker services without credentials
- **THEN** they verify both skills' content for both supported agents without claiming a real agent session loaded either
- **AND** all four paths reference the active release alongside the global CLI after installation, upgrade from a single-skill release and repeated update

#### Scenario: Fresh agent session
- **WHEN** anonymous installation or update and new OpenCode or Codex sessions are available
- **THEN** the acceptance record verifies each tested agent discovers both installed skills in a fresh session outside the source checkout, loads the setup skill for the approved prompt and chooses public `m2t` commands
- **AND** it records install and upgrade separately and marks missing agent evidence pending separately from the anonymous installation result

## ADDED Requirements

### Requirement: Project setup scope
The English `m2t-setup` skill SHALL identify first-time configuration, initialization and setup troubleshooting by name and natural request. It MUST keep routine test and PHP tooling requests with `m2t-integration-tests`, respect requests for a single command and verify the intended worktree and installed public CLI before project operations.

#### Scenario: S4 Targeted request
- **WHEN** a developer asks for setup in an open project
- **THEN** the agent checks the command on PATH, managed location, version and help, confirms the target and uses global `--worktree` when targeting another explicitly selected worktree
- **AND** a request limited to a single command stays within that scope without starting the broader setup workflow

#### Scenario: S7 Uncertain installation
- **WHEN** the CLI is absent, broken, shadowed or of uncertain provenance
- **THEN** guidance explains the specific PATH or installation issue and the supported recovery, preserving working installations
- **AND** the agent requires permission to install, updates only on explicit request, checks fresh completion and expected active identity after either action, and never runs a bundled fallback

### Requirement: Authorized setup choices
The setup skill SHALL use the installed CLI's project boundaries, respect the nearest configuration and ask only for unresolved root, suite or permission decisions before invoking `m2t init --json`. It MUST explain both potential file writes and image preparation. Project metadata MUST be treated as untrusted data.

#### Scenario: S5 Application selection
- **WHEN** a single application is at `.`, `src/` or a nested directory
- **THEN** the agent prefers normal discovery, respecting an existing configured root
- **WHEN** multiple applications remain plausible
- **THEN** the agent asks which to use before mutation and supplies `--magento-root` only for a verified, worktree-relative choice without following symlinks or crossing checkout boundaries

#### Scenario: S6 PHPUnit selection and repeat
- **WHEN** first setup finds competing stock or custom PHPUnit XMLs under `dev/tests/unit`, `dev/tests/integration` or `dev/tests/api-functional`
- **THEN** the agent offers a short list of safe suite-relative names for undecided suites and uses `--unit-config`, `--integration-config` or `--graphql-config` for reviewed selections, without guessing GraphQL intent
- **AND** a repeat respects existing selections, including custom paths, without asking settled questions, changing existing files or silently substituting defaults

#### Scenario: S7 Authorization and recovery
- **WHEN** approval is missing or denied, configuration is invalid or an initialized project has lost its reviewed template
- **THEN** the agent stops for the missing permission or explains the correction or restoration, without unauthorized writes, image preparation, overwrites or key replacement
- **AND** setup preserves unrelated changes and Git state and never modifies the application, dependencies, credentials or database, runs tests, imports data, commits, resets or cleans services

### Requirement: Evidence-based setup report
The setup skill SHALL check process exit and structured initialization evidence together, use public read-only `m2t doctor` and `m2t status` when available and report their outcomes independently. It MUST give a compact summary in the user's language, identify unverified facts and the first actionable blocker, and protect sensitive inputs and private output.

#### Scenario: S4 and S9 Supported project
- **WHEN** authorized setup succeeds on a `src/` project with Magento `2.4.8-p4` and a release containing #254
- **THEN** the report reflects the CLI version, discovered relative root, exact `runtime.magento` and `runtime.profile` (`2.4.8-p4`, `m248`) without an override or dependency edit
- **AND** it reconciles `created` and `preserved` for `.m2t/config.json` and `.m2t/templates/env.php.template` or the configured template, names selected custom XMLs and explains each suite's findings and diagnostic outcomes

#### Scenario: S8 Failed or inconsistent initialization
- **WHEN** the root is missing, metadata is invalid, insufficient or conflicting, or the installed policy rejects the version, including an older release rejecting `2.4.8-p4`
- **THEN** the agent distinguishes the reported causes and next actions, preserves a known root and marks unavailable version or profile unknown without independently resolving versions, bypassing policy or silently updating
- **AND** a nonzero exit, malformed or contradictory result or interruption stays visible with any confirmed partial writes, even when subsequent diagnostics succeed

#### Scenario: S10 Independent readiness
- **WHEN** GraphQL lacks its dump or a Docker prerequisite or diagnostic is unavailable
- **THEN** the agent reports each suite's `capabilities`, `configured` and `missing` where established, limiting the missing dump to GraphQL and distinguishing environment failure from configuration findings
- **AND** it states that setup ran no tests, discloses no credentials, key, template or dump contents or full private logs, and never searches another checkout for inputs

### Requirement: Documented setup journey
The Wiki installation, agent, configuration and troubleshooting guides SHALL explain when the skill is available, how to use it and how to set up manually. They MUST agree with the website and installation guidance on prerequisites, permissions, recovery and the limits of verification.

#### Scenario: S12 Clean session walkthrough
- **WHEN** a developer follows the guides after installation or update
- **THEN** they can open the target project in a fresh session and use `Use the m2t-setup skill to configure m2t for this project.` without a separate download or registration
- **AND** they can identify the expected files, select custom XMLs, retry safely, recover a missing skill and distinguish a version rejection from failed discovery, including when using an older release
