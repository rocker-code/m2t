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
- **WHEN** a Magento or test suite field or selected input would access an excluded runtime file, symlink, device, absolute path or location outside its permitted directory
- **THEN** the command rejects it without reading that target, modifying it or falling back to another configuration

#### Scenario: Git settings coexist with tests
- **WHEN** a valid v1 document contains a `git` section with an external Composer directory permitted for `m2t git`
- **THEN** init and suite selection accept the recognized `git` settings without accessing external Git mount inputs, and init preserves the existing document
- **AND** an installation using a v1 document without `git` retains the same suite defaults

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

### Requirement: Exact project image selection
Init SHALL resolve the selected application's exact Magento profile before Docker acquisition or publication using current local metadata and the current package. It MUST require no additional flags, prompts or host PHP. It SHALL prepare the runner plus the unique union of services for suites with complete inputs after planned writes. It MUST NOT start containers or services, import data, install project dependencies or run tests.

#### Scenario: Selected store and suite availability
- **WHEN** the configured v1 root selects one of several applications or initial discovery uses an explicit root
- **THEN** only that application determines the runner, even with no configured suites
- **AND** integration adds database, search and AMQP; GraphQL adds those services and cache, counting a pending new template as available; unit adds no service

#### Scenario: Rejected selection
- **WHEN** root discovery, explicit inputs, exact version resolution or package verification fails
- **THEN** init reports the cause without downloads, builds, project writes or fallback selection

### Requirement: Verified selective image preparation
Init SHALL inspect immutable identities for linux/amd64, acquire only absent images and verify digest, platform and required labels on reuse and acquisition. A tag alone MUST NOT suffice. Source checkouts SHALL build only missing selected M2T variants with verifiable candidate identity. Preparation MUST preserve unrelated images and keep machine state out of project configuration.

#### Scenario: Cached images and changed requirements
- **WHEN** another checkout needs the same images with the registry offline
- **THEN** init succeeds without pulls or builds and uses independent project files
- **AND** a later branch, lock, package or local image change causes fresh selection and inspection with only missing requirements acquired

#### Scenario: Interruption and mismatch
- **WHEN** a download fails or an observed identity, platform or label conflicts
- **THEN** init fails before publishing files, retains verified images and leaves no active stale selection
- **AND** retry reuses verified progress and never accepts a mismatched image

#### Scenario: Concurrent projects
- **WHEN** worktrees initialize concurrently with overlapping image requirements
- **THEN** each verifies its own selection and serialized acquisition rechecks local availability before downloading or building

### Requirement: Machine-readable configuration result
`init --json` SHALL emit one bounded JSON object on stdout with `version`, `action`, `result`, `magento_root`, `created`, `preserved`, `capabilities`, `exit_code`, `error_code`, `guidance` and additive `runtime`. Paths SHALL be safe project-relative names. Each suite SHALL expose `configured` and `missing` as static findings for its selected paths. Exit status MUST match the result.

#### Scenario: Runtime reporting
- **WHEN** init returns a machine result
- **THEN** `runtime` is null until resolution, then contains `magento`, `profile` and nonnegative integer `pulled`, `built` and `reused` counts of unique verified images, including completed progress on failure
- **AND** success confirms image availability and file findings without claiming running services or passing tests

#### Scenario: Optional GraphQL inputs missing
- **WHEN** unit and integration have their inputs and `db/dump.sql` is absent
- **THEN** successful image preparation permits exit 0, reports the missing dump and GraphQL `configured: false`, and leaves both other suites usable

#### Scenario: Absent distribution files
- **WHEN** a new project has only `dev/tests/unit/phpunit.xml.dist` among the suite inputs
- **THEN** the v1 result reports the existing unit XML in `preserved`, unit configured and missing native paths for the other suites
- **AND** repeating init after those inputs appear refreshes the findings and image selection without creating more files

#### Scenario: Failure in unattended operation
- **WHEN** input is ambiguous, invalid, Docker is unavailable, download or verification fails or a write cannot complete
- **THEN** one failure object reports a distinct stable error code, nonzero status, any completed writes and a safe corrective action without prompts, credentials, input contents or raw subprocess output
- **AND** diagnostics stay on stderr and unknown failures give a safe retry or repair action

#### Scenario: Human output
- **WHEN** init succeeds without machine mode
- **THEN** concise English summaries distinguish cached, downloaded and built images with correct singular and plural forms alongside existing file and capability findings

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
