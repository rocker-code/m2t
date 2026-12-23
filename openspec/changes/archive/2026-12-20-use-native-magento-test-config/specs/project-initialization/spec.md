# Spec Delta

## MODIFIED Requirements

### Requirement: Versioned project settings
Init SHALL produce `.m2t/config.json` with integer `version: 1`, the selected `magento_root` and every `unit`, `integration` and `graphql` path explicitly populated, even for absent suites. Omitted optional values SHALL resolve to the same native defaults. Configuration MUST be data only. Invalid versions, duplicate or unknown fields, invalid types and unsafe paths SHALL be rejected before using the inputs.

#### Scenario: Defaults and overrides
- **WHEN** a version 1 configuration supplies only the settings that differ
- **THEN** `magento_root` defaults to `src`, PHPUnit and installation paths resolve from their suite directories under the Magento root, and GraphQL `dump` and `env_template` resolve from the project root with defaults `db/dump.sql` and `.m2t/templates/env.php.template`
- **AND** selecting `.` or a nested application changes suite locations without moving the dump or template

#### Scenario: Explicit native defaults
- **WHEN** a project initializes without custom XML selections
- **THEN** `unit.phpunit` and `integration.phpunit` both contain `phpunit.xml.dist` and `integration.install_config` contains `etc/install-config-mysql.php.dist`
- **AND** `graphql.phpunit` contains `phpunit_graphql.xml.dist`, `graphql.install_config` contains `config/install-config-mysql.php.dist` and both project-relative GraphQL paths are explicitly recorded
- **AND** resolving omitted suite fields yields the same values even if files with former M2T names exist

#### Scenario: Untrusted paths
- **WHEN** a field or selected input would access an excluded runtime file, symlink, device, absolute path or location outside its permitted directory
- **THEN** the command rejects it without reading that target, modifying it or falling back to another configuration

### Requirement: Bounded and repeatable writes
Only explicit init SHALL create project configuration. Its only published files SHALL be `.m2t/config.json` and `.m2t/templates/env.php.template`. It MUST preserve all existing files, contents and permissions, E2E adapters and Git state. It SHALL report conflicts without overwriting or silently retargeting settings. Repetition and interrupted or concurrent attempts MUST leave complete files and permit safe recovery.

#### Scenario: Repeated initialization
- **WHEN** init runs again after a user edits a selected XML or pins a custom application root
- **THEN** it uses the existing settings, preserves every existing file byte for byte and reports no new files for an already complete project
- **AND** an incompatible explicit root or XML selection reports `configuration_conflict` even if another XML has identical contents

#### Scenario: Missing template after initialization
- **WHEN** an initialized project loses its key-bearing template
- **THEN** the agent receives recovery guidance to restore the reviewed template and init never silently rotates the key

#### Scenario: Two agents initialize together
- **WHEN** two agents initialize the same project or one attempt stops between file creations
- **THEN** no agent replaces another's files, no incomplete document is accepted and a retry preserves any complete published template

#### Scenario: Read-only suite directories
- **WHEN** all five distribution inputs are readable, the suite directories are read-only and the project permits creating `.m2t` files
- **THEN** fresh `init --json` succeeds with exactly the template and configuration in `created`
- **AND** no suite files or directories are created, changed or removed

### Requirement: Machine-readable configuration result
`init --json` SHALL emit one bounded JSON object on stdout with `version`, `action`, `result`, `magento_root`, `created`, `preserved`, `capabilities`, `exit_code`, `error_code` and `guidance`. Paths SHALL be safe project-relative names. Each suite SHALL expose `configured` and `missing` as static findings for its selected paths. Exit status MUST match the result. Success SHALL never claim runtime readiness or passing tests.

#### Scenario: Optional GraphQL inputs missing
- **WHEN** unit and integration have their inputs and `db/dump.sql` is absent
- **THEN** initialization succeeds with exit 0, reports the missing dump and GraphQL `configured: false`, and leaves both other suites usable

#### Scenario: Absent distribution files
- **WHEN** a new project has only `dev/tests/unit/phpunit.xml.dist` among the suite inputs
- **THEN** the v1 result reports the existing unit XML in `preserved`, unit configured and missing native paths for the other suites
- **AND** repeating init after those inputs appear refreshes the findings without creating more files

#### Scenario: Failure in unattended operation
- **WHEN** input is ambiguous, invalid or a write cannot complete
- **THEN** one failure object reports a stable error code, nonzero status, any completed writes and a safe corrective action without prompts, input contents or raw subprocess output

### Requirement: Initialized test commands
`unit`, `test` including `--manifest` and `--resume`, and `graphql` SHALL resolve the selected worktree's nearest project configuration from the current directory or `--worktree` and require valid inputs for the requested suite before provisioning. Selection paths SHALL be Magento-root-relative. Commands MUST NOT initialize implicitly, cross checkout boundaries or silently substitute another project.

#### Scenario: Missing configuration
- **WHEN** an agent invokes a test in an uninitialized Magento project
- **THEN** it exits 78 with `project_not_initialized` and `m2t init --json` guidance before Docker, run registration or checkout writes
- **AND** help, standalone `m2t exec -- php -v`, existing evidence queries and the separate E2E adapter interface remain available

#### Scenario: Integration defaults and explicit selection
- **WHEN** `test` runs from a nested module with several PHPUnit files present
- **THEN** it uses the selected integration XML and installation source, honors a safe suite-relative `--config` override and preserves test arguments, glob expansion, filters, reports and exit semantics
- **AND** a missing selected file fails without guessing another filename

#### Scenario: Scope isolation
- **WHEN** two worktrees have different roots or an agent changes the selected application in a worktree
- **THEN** the selected application supplies the current sources and incompatible dependencies or database state cannot be reused as verified for that application

#### Scenario: Configuration edits and repeated selection
- **WHEN** an agent changes a selected source or overrides a suite path in one initialized worktree and repeats the command
- **THEN** the current selection applies without reinitialization, searching for alternative suite filenames or rediscovering candidate Magento roots
- **AND** another worktree retains its own settings and sources, and `--resume` rejects changed integration inputs before launching children

## REMOVED Requirements

### Requirement: Derived suite templates
**Reason**: Publishing duplicate XML and installation templates creates maintenance work and can hide updates to Magento's distribution inputs.
**Migration**: Pre-release change. Select native or explicit suite inputs directly. No automatic migration, deletion or fallback lookup is provided.

## ADDED Requirements

### Requirement: Direct suite source selection
The configured XML and installation paths SHALL select the original files in `dev/tests/unit`, `dev/tests/integration` or `dev/tests/api-functional`. On first init, `--unit-config`, `--integration-config` and `--graphql-config` SHALL record reviewed XML filenames directly in the corresponding `phpunit` fields. Selection, bootstrap, filters, extensions and relative references MUST survive except for required private sandbox settings.

#### Scenario: Standard Magento suites
- **WHEN** the project supplies the five native files and the agent initializes and runs each available suite
- **THEN** M2T uses the configured sources without requiring any generated suite files in the checkout
- **AND** a subsequent edit to a distribution file takes effect on the next applicable run

#### Scenario: Different suite sources
- **WHEN** a caller names a reviewed custom integration XML alongside the stock XML and leaves unit and GraphQL unspecified
- **THEN** only `integration.phpunit` records the requested filename and the other suites use their distribution sources
- **AND** an explicitly missing, malformed or unsafe XML source fails before publication without substituting a default

#### Scenario: A selected source disappears
- **WHEN** a configured XML or installation source is absent and another candidate exists
- **THEN** executing the affected suite fails with exit 78 before provisioning and points to the selected input
- **AND** no command silently selects a different file or manufactures a replacement
