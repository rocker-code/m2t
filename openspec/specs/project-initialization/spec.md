# project-initialization Specification

## Purpose

Let agents initialize a Magento test project once and select the same reviewed inputs from any worktree without project-specific knowledge in m2t.

## Requirements

### Requirement: Noninteractive project discovery
`m2t [--worktree <project>] init [--magento-root <relative-directory>] [--json]` SHALL discover one Magento application within the selected project without prompting, starting containers, running project code, installing dependencies or accessing credentials. An explicit root MUST select a valid application within the project. Ambiguous discovery SHALL require an explicit selection before any write.

#### Scenario: Conventional and alternate layouts
- **WHEN** the selected repository contains one Magento application at `src`, `.`, `backend` or `backend/magento`
- **THEN** init records its normalized project-relative root and locates available suites below it even if integration tests are absent

#### Scenario: Several applications
- **WHEN** two installations are detected, including one in `src`
- **THEN** init fails without writes and directs the agent to `--magento-root`
- **AND** a retry with a valid explicit selection affects only that application and the project configuration

#### Scenario: Missing or unsafe root
- **WHEN** no installation is found or the selected root is absolute, traverses a parent, follows a symlink or lacks Magento markers
- **THEN** init fails before publishing any files and identifies the selection problem

### Requirement: Versioned project settings
Init SHALL produce `.m2t/config.json` with integer `version: 1`, `magento_root`, `unit`, `integration` and `graphql` and their explicit defaults. Omitted optional values SHALL resolve to the same conventions. Configuration MUST be data only. Invalid versions, duplicate or unknown fields, invalid types and unsafe paths SHALL be rejected before using the inputs.

#### Scenario: Defaults and overrides
- **WHEN** a version 1 configuration supplies only the settings that differ
- **THEN** `magento_root` defaults to `src`, PHPUnit and installation paths resolve from their suite directories under the Magento root, and GraphQL `dump` and `env_template` resolve from the project root with defaults `db/dump.sql` and `.m2t/templates/env.php.template`
- **AND** selecting `.` or a nested application changes suite locations without moving the dump or template

#### Scenario: Untrusted paths
- **WHEN** a field or selected input would access an excluded runtime file, symlink, device, absolute path or location outside its permitted directory
- **THEN** the command rejects it without reading that target, modifying it or falling back to another configuration

### Requirement: Derived suite templates
Init SHALL derive m2t files beside the distribution sources of each available suite and preserve the originals. `--unit-config`, `--integration-config` and `--graphql-config` SHALL select explicit alternative PHPUnit XML sources in their suite directories. Other custom files SHALL never be picked by name guessing. Selection, bootstrap, filters, extensions and relative references MUST survive except for required sandbox settings.

#### Scenario: Standard Magento suites
- **WHEN** Magento supplies `dev/tests/unit/phpunit.xml.dist`, `dev/tests/integration/phpunit.xml.dist` and `dev/tests/api-functional/phpunit_graphql.xml.dist`
- **THEN** the first two yield `phpunit-m2t.xml.dist` in their respective directories and the last yields `phpunit-m2t-graphql.xml.dist` with `TESTS_BASE_URL` set to `http://m2t.test:8080/`
- **AND** integration `etc/install-config-mysql.php.dist` and functional `config/install-config-mysql.php.dist` yield `install-config-m2t-mysql.php.dist` in their respective directories

#### Scenario: Different suite sources
- **WHEN** a caller names a reviewed custom integration XML alongside the stock XML and leaves unit and GraphQL unspecified
- **THEN** only integration derives from the requested file and the other suites use their distribution sources
- **AND** an explicitly missing, malformed or unsafe source fails without substituting a default

### Requirement: Stable disposable test template
Init SHALL create `.m2t/templates/env.php.template` with one freshly generated random Magento-compatible test key fixed in the template. Versioning that template SHALL suffice to share the key across worktrees and CI. No global key, environment override, development settings or per-worktree key store SHALL be required. Init SHALL never generate, copy, download or import a database dump.

#### Scenario: Separate projects and shared worktrees
- **WHEN** two projects initialize independently and one checks its template into source control
- **THEN** the projects have independently generated keys and every checkout of the committed template uses its exact key
- **AND** no command exposes the key in diagnostics, structured output or run metadata

#### Scenario: Compatible test dump
- **WHEN** a project supplies a reviewed test template containing a fixed key compatible with its synthetic dump
- **THEN** repeating init preserves that key and GraphQL uses it without consulting the developer's environment

### Requirement: Bounded and repeatable writes
Only explicit init SHALL create project configuration. It MUST preserve all existing files, including edited derivatives, original contents and permissions, E2E adapters and Git state. It SHALL report conflicts without overwriting or silently retargeting existing settings. Repetition and interrupted or concurrent attempts MUST leave complete files and permit safe recovery.

#### Scenario: Repeated initialization
- **WHEN** init runs again after a user edits a derived XML or pins a custom application root
- **THEN** it uses the existing settings, preserves every existing file byte for byte and reports no new files for an already complete project
- **AND** an incompatible explicit root or attempted replacement reports a conflict

#### Scenario: Missing template after initialization
- **WHEN** an initialized project loses its key-bearing template
- **THEN** the agent receives recovery guidance to restore the reviewed template and init never silently rotates the key

#### Scenario: Two agents initialize together
- **WHEN** two agents initialize the same project or one attempt stops between file creations
- **THEN** no agent replaces another's files, no incomplete document is accepted and a retry preserves any complete published template

### Requirement: Machine-readable configuration result
`init --json` SHALL emit one bounded JSON object on stdout with `version`, `action`, `result`, `magento_root`, `created`, `preserved`, `capabilities`, `exit_code`, `error_code` and `guidance`. Paths SHALL be safe project-relative names. Each suite SHALL expose `configured` and `missing` as static findings. Exit status MUST match the result. Success SHALL never claim runtime readiness or passing tests.

#### Scenario: Optional GraphQL inputs missing
- **WHEN** unit and integration have their inputs and `db/dump.sql` is absent
- **THEN** initialization succeeds with exit 0, reports the missing dump and GraphQL `configured: false`, and leaves both other suites usable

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
- **THEN** it resolves the project's integration XML and installation derivative, honors a safe suite-relative `--config` override and preserves test arguments, glob expansion, filters, reports and exit semantics
- **AND** a missing selected file fails without guessing another filename

#### Scenario: Scope isolation
- **WHEN** two worktrees have different roots or an agent changes the selected application in a worktree
- **THEN** the selected application supplies the current sources and incompatible dependencies or database state cannot be reused as verified for that application
