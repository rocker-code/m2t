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

### Requirement: Preserve test outcomes and access boundaries
The skill SHALL retain the existing selection, bounded summary/error and private operational-log contract for integration, GraphQL and unit tests, hooks, generic exec, durable run evidence and explicit source/Git access. It SHALL distinguish tests that ran and failed from preparation/diagnostic failures without routinely reading successful logs, suppressing available failure evidence or rewriting exit codes. It SHALL NOT instruct a verbose or streaming mode on execution commands.

#### Scenario: PHPUnit fails
- **WHEN** a selected test runs and fails
- **THEN** the agent preserves the original status and requested JUnit, inspects only a relevant limited excerpt as needed, and does not reinterpret the summary as proof of success or demand raw PHPUnit output on the caller stream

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

### Requirement: Reproducible consumer example
The documentation SHALL specify the versioned project adapter contract and demonstrate the agent driving an independent HTTP client through a complete local and CI cycle. The example SHALL separate backend readiness from client outcomes and keep the executor under consumer control.

#### Scenario: CI client fails
- **WHEN** the example runs with a job-specific ID and the client fails
- **THEN** finalization attempts cleanup only for that owned selection, retains the client failure and reports any cleanup failure separately
- **AND** the example describes safe recovery if runner loss prevents finalization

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

### Requirement: Explicit authorization for continuous reading
The distributed skill, CLI help and public command documentation SHALL prominently distinguish operator follow in another terminal from agent diagnosis. They MUST direct agents to use summaries first and prohibit autonomous follow, including `tail -f`, repeated reads, polling loops and streaming subprocesses. Only an explicit user request for the agent to perform follow authorizes `m2t logs -f` or `--follow`.

#### Scenario: Waiting or implementing
- **WHEN** a run is quiet or a user asks an agent to build the feature or run tests
- **THEN** guidance forbids filling the wait with continuous output or treating feature or test authorization as consent to follow

#### Scenario: Separate examples
- **WHEN** a reader consults help, documentation or the installed skill
- **THEN** operator follow is clearly labelled separately from a bounded agent example such as `m2t logs <id> --tail 30` after failure
- **AND** agents expand excerpts only for a concrete diagnostic need, avoid complete success logs and protect unredacted content from disclosure

### Requirement: Asynchronous delivery cleanup handoff
The distributed skill SHALL teach agents to collect public IDs from bounded execution summaries, confirm delivery before dispatch and pass a fixed project root and explicit actions to a closeout subagent. The workflow SHALL let the main queue continue independently and retain a bounded per-target result and exit code for review and retry. Scheduling, delivery confirmation and checkout policy belong to the agent workflow.

#### Scenario: Collect and dispatch
- **WHEN** a delivery uses disposable project helpers or requests release of idle integration search memory
- **THEN** the agent records the corresponding `exec-…` IDs and, only for the requested stop, the latest successful standalone integration `run-…` ID
- **AND** no worker acts before confirmation or on an empty selection; the worker uses public `m2t gc selected` preview and explicit confirmation for the authorized targets in the original project

#### Scenario: Main queue advances while the worker runs
- **WHEN** the worker is still processing its selection
- **THEN** the next task can begin without waiting for cleanup, and completion is recorded separately from test and delivery outcomes

#### Scenario: Recover a partial result
- **WHEN** one target fails or is preserved while another succeeds
- **THEN** closeout records each ID, action, status and reason, distinguishes completed targets from unresolved ones and can retry the same selection after checking the reason
- **AND** the agent never substitutes a newer ID, infers targets from logs or Docker, deletes a checkout or escalates to global GC, teardown, pruning or manual Docker changes

### Requirement: Agent-operated Git workflow
The distributed skill SHALL teach agents to use `m2t git` for the intended checkout and link to the Git configuration guide. It SHALL distinguish inspection, checkout or index writes, and remote publication, and direct agents to preserve hook failures without altering hooks or accessing credential contents.

#### Scenario: Authorized commit or push without host PHP
- **WHEN** an agent needs to commit or publish on a project with PHP hooks
- **THEN** it selects the intended worktree, uses `m2t git` for the authorized operation, and treats Git success as necessary before claiming it completed
- **AND** on a hook or configuration failure it reports the diagnostic and does not fall back to a hook-bypassing command

#### Scenario: Missing SSH configuration
- **WHEN** an authorized push fails because an SSH input is missing or invalid
- **THEN** the skill directs the agent to the documented `.m2t/config.json` settings and diagnostics without asking it to read or copy a private key
