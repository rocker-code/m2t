# Spec Delta

## MODIFIED Requirements

### Requirement: Project-agnostic command selection
`m2t exec` SHALL accept `-- <nonempty argv>` and run that argv directly, without implicit shell parsing. Except for the strictly eligible runner-only PHP version preflight, it SHALL run in the selected Composer directory, locate a project from the current directory or global `--worktree`, support Composer at project root or `src/`, and allow `--composer-dir <project-relative-directory>` to disambiguate or select another subdirectory. A missing, escaping, or ambiguous Composer directory SHALL fail before Docker execution for project-dependent commands.

#### Scenario: Root and src projects
- **WHEN** a project-dependent `m2t exec` command runs from a nested directory of a root-Composer project, or `m2t exec -- composer validate` runs from a project whose only Composer file is `src/composer.json`
- **THEN** each command runs in its own Composer directory, without Magento integration layout or PHP/Composer on the host

#### Scenario: Explicit project and Composer directory
- **WHEN** an operator specifies `--worktree <path>` and `exec --composer-dir packages/tool -- php -v`
- **THEN** the selected project is the one containing that path and the process working directory is its `packages/tool` directory

#### Scenario: Ambiguity and invalid options
- **WHEN** a project-dependent command selects competing Composer directories without an unambiguous root or `src/` selection, a relative directory escapes the project, or argv is empty
- **THEN** the CLI exits with a usage/configuration error identifying the input that must be supplied and launches no command

## ADDED Requirements

### Requirement: Strict runner-only PHP version preflight
When no project selector, source/Git authority or coverage option was supplied, `m2t exec -- php -v` SHALL run against only the selected runner image without resolving or copying a project, preparing vendor, reading Composer manifests or credentials, or mounting host source, Git metadata, HOME or Docker socket. Empty supplied selectors disable the fast path. All other invocations SHALL retain existing full validation and preparation.

#### Scenario: Version inside or outside a Composer project
- **WHEN** an operator runs exactly `m2t exec -- php -v` inside a worktree or in an existing directory outside any Composer project, without cache or configured Composer credentials
- **THEN** the runner prints its PHP version without source snapshot, vendor preparation, project mounts or Magento services; its tool container has the existing invocation identity and no `/project` working-directory dependency

#### Scenario: Explicit authority and nonmatching argv remain on full path
- **WHEN** an operator runs `php -v` with explicit project selection, source/Git access or coverage requirement, or runs `php --version`, `php -v` with extra argv, `composer validate`, GrumPHP or an unknown command
- **THEN** the invocation follows the existing project resolution, prerequisites and access rules; an invalid project remains an error rather than being bypassed

#### Scenario: Explicit selectors with empty values are not absence
- **WHEN** an operator supplies `--worktree=` or `exec --composer-dir ''` with `-- php -v`, from either a project or a directory without one
- **THEN** the runner-only preflight does not run; the existing project-dependent validation/execution path applies or a usage error is returned before launching the tool

#### Scenario: Preflight output, failure and isolation
- **WHEN** the runner-only command succeeds, fails or is interrupted while another `exec` invocation runs
- **THEN** native output and the actual status or interrupt status are preserved, applicable stages have elapsed-time diagnostics and omitted stages are identified, cleanup verifies immutable container ID and invocation labels (never force-removes by name) without interfering with the other invocation, and credentials and arbitrary argv are absent from progress logs

### Requirement: Fast path preserves exec resource safety
The version preflight SHALL retain bounded orphan-volume reconciliation, a per-invocation receipt and lock, and verified container identity and cleanup. It SHALL NOT create its own disposable source/vendor volume or vendor-cache lock.

#### Scenario: Recovery and identity remain active on the fast path
- **WHEN** a version preflight runs while a previous exec left a proven orphan, an ambiguous or referenced volume exists, or its own Docker launch fails or is interrupted
- **THEN** bounded recovery applies the existing ownership/grace/reference rules and preserves uncertain or active resources; the fast path leaves no source/vendor volume of its own, and only its own verified container may be cleaned up, with the original nonzero status retained on cleanup failure
