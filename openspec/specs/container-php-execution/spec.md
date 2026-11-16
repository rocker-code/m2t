# container-php-execution Specification

## Purpose
Runs consumer-owned PHP and Composer tools in a one-shot container with explicit project and Git access, without requiring PHP on the host or starting Magento test services.

## Requirements

### Requirement: Project-agnostic command selection
`m2t exec` SHALL run nonempty argv directly without implicit shell parsing. Except for the eligible runner-only PHP version preflight, it SHALL select a Composer directory from the current directory or `--worktree`, supporting root, `src/` and explicit project-relative `--composer-dir`. Missing, escaping or ambiguous Composer directories SHALL fail before Docker execution for project-dependent commands.

#### Scenario: Root and src projects
- **WHEN** a project-dependent `m2t exec` command runs from a nested directory of a root-Composer project, or `m2t exec -- composer validate` runs from a project whose only Composer file is `src/composer.json`
- **THEN** each command runs in its own Composer directory, without Magento integration layout or PHP/Composer on the host

#### Scenario: Explicit project and Composer directory
- **WHEN** an operator specifies `--worktree <path>` and `exec --composer-dir packages/tool -- php -v`
- **THEN** the selected project is the one containing that path and the process working directory is its `packages/tool` directory

#### Scenario: Ambiguity and invalid options
- **WHEN** a project-dependent command selects competing Composer directories without an unambiguous root or `src/` selection, a relative directory escapes the project, or argv is empty
- **THEN** the CLI exits with a usage/configuration error identifying the input that must be supplied and launches no command

### Requirement: Strict runner-only PHP version preflight
When no project selector, source/Git authority or coverage option was supplied, `m2t exec -- php -v` SHALL run against only the selected runner image without resolving or copying a project, preparing vendor, reading Composer manifests or credentials, or mounting host source, Git metadata, HOME or Docker socket. Empty supplied selectors disable the fast path. All other invocations SHALL retain existing full validation and preparation.

#### Scenario: Version inside or outside a Composer project
- **WHEN** an operator runs exactly `m2t exec -- php -v` inside a worktree or in an existing directory outside any Composer project, without cache or configured Composer credentials
- **THEN** the runner's PHP version is recorded in the host log and the caller receives a bounded success summary without source snapshot, vendor preparation, project mounts or Magento services; its tool container has the existing invocation identity and no `/project` working-directory dependency

#### Scenario: Explicit authority and nonmatching argv remain on full path
- **WHEN** an operator runs `php -v` with explicit project selection, source/Git access or coverage requirement, or runs `php --version`, `php -v` with extra argv, `composer validate`, GrumPHP or an unknown command
- **THEN** the invocation follows the existing project resolution, prerequisites and access rules; an invalid project remains an error rather than being bypassed

#### Scenario: Explicit selectors with empty values are not absence
- **WHEN** an operator supplies `--worktree=` or `exec --composer-dir ''` with `-- php -v`, from either a project or a directory without one
- **THEN** the runner-only preflight does not run; the existing project-dependent validation/execution path applies or a usage error is returned before launching the tool

#### Scenario: Preflight output, failure and isolation
- **WHEN** the runner-only command succeeds, fails or is interrupted while another `exec` invocation runs
- **THEN** native output is preserved in its host log and the actual status or interrupt status in the bounded result, applicable stage timings remain in evidence, omitted stages are identifiable, cleanup verifies immutable container ID and invocation labels (never force-removes by name) without interfering with the other invocation, and credentials and arbitrary argv are absent from M2T diagnostics

### Requirement: Fast path preserves exec resource safety
The version preflight SHALL retain bounded orphan-volume reconciliation, a per-invocation receipt and lock, and verified container identity and cleanup. It SHALL NOT create its own disposable source/vendor volume or vendor-cache lock.

#### Scenario: Recovery and identity remain active on the fast path
- **WHEN** a version preflight runs while a previous exec left a proven orphan, an ambiguous or referenced volume exists, or its own Docker launch fails or is interrupted
- **THEN** bounded recovery applies the existing ownership/grace/reference rules and preserves uncertain or active resources; the fast path leaves no source/vendor volume of its own, and only its own verified container may be cleaned up, with the original nonzero status retained on cleanup failure

### Requirement: Literal tool process and stream semantics
The CLI SHALL pass argument boundaries and metacharacters unchanged, capture native stdout/stderr in a private host log rather than stream them to the caller, forward available stdin, allocate a TTY only for an interactive terminal where capture remains reliable, propagate interruptions to the container process, and return the command's actual exit code when it ran. Shell interpretation SHALL occur only if the user explicitly invokes a shell as argv.

#### Scenario: Literal metacharacters
- **WHEN** argv contains spaces, quotes, semicolons and `$()` text without an explicit shell
- **THEN** the tool receives those literal arguments, with no command substitution or second process

#### Scenario: Pipe and interactive input
- **WHEN** the tool reads from a pipe without TTY or from an interactive terminal
- **THEN** it receives stdin in both cases, receives a TTY only in the latter where safe capture is available, and its output is captured rather than shown live

#### Scenario: Failure and interruption
- **WHEN** a tool exits nonzero, receives Ctrl-C, or fails to start
- **THEN** its status (or conventional interrupt status 130) and log location or explicit log-unavailable diagnostic reach the caller; the CLI never reports success from a failed launch

### Requirement: Explicit source and Git access
Default execution SHALL use an isolated writable copy of the selected source without access to the original worktree or Git metadata. `--write` SHALL grant write access to original project files under the host UID/GID, with shared vendor read-only. `--git` SHALL grant Git context read-only in isolation or writable only with `--write`, including linked-worktree gitdir and common-dir. No mode SHALL automatically stage, commit, chmod or chown the worktree.

#### Scenario: Default copy versus authorized edit
- **WHEN** a tool edits a file in default mode and the same tool runs with `--write`
- **THEN** the default edit stays inside disposable storage, whereas the explicitly writable run updates the selected host file under the caller's UID/GID and does not write shared vendor

#### Scenario: Linked-worktree Git metadata
- **WHEN** a linked worktree stores `.git` as a file pointing outside its source root and the operator supplies `--git`
- **THEN** Git commands see that worktree's HEAD, index and common repository correctly; without `--git` the process cannot read that Git context

#### Scenario: Git permissions match access mode
- **WHEN** a Git-aware command attempts to modify the index in isolated mode or with `--write` alone, versus with both `--write --git`
- **THEN** only the latter grants writable Git metadata; the first two do not change the host index or shared Git metadata

### Requirement: Compatible dependency preparation without Magento services
`exec` SHALL reuse the runner image and reuse complete, immutable vendor only when all build inputs are covered by its cache identity or proven unchanged. Otherwise it SHALL build fresh disposable vendor. It SHALL NOT use host `vendor`, start Magento services or change existing commands' cache keys/permissions. Without a lock it SHALL allow tools not requiring vendor; missing dependencies SHALL not be reported as success.

#### Scenario: Proven-compatible non-path cache reused, changed lock invalidates
- **WHEN** a locked project without local `path` repositories, local-input-dependent scripts or plugins runs twice with a complete vendor entry and otherwise unchanged build inputs, then changes `composer.lock` or runner image
- **THEN** the second run reuses only that proven-compatible entry, while the changed lock/image cannot reuse it

#### Scenario: Local-input-dependent script or plugin without a path repository
- **WHEN** a locked non-path project has a Composer install script or plugin that reads a mutable local file, changes only that file after a run, and runs again with unchanged manifest and lock
- **THEN** the second run uses a fresh build (or an entry whose identity demonstrably covers that file) and observes the updated output, not a stale vendor cache hit

#### Scenario: Same-project path package changes without a lock change
- **WHEN** a locked Composer project declares a local `path` repository, runs a tool, changes that repository's package files without modifying `composer.json` or `composer.lock`, and runs again
- **THEN** the second tool observes the updated package; no cached vendor entry from the first invocation is reused

#### Scenario: Distinct projects with matching manifests and path repositories
- **WHEN** two projects have identical Composer manifests and locks but different bytes in their local `path` repository packages
- **THEN** each tool observes its own package and cannot use the other project's vendor entry

#### Scenario: No lock and no Magento
- **WHEN** a standalone Composer project without `composer.lock` runs `php -v` or `composer validate`
- **THEN** neither command is blocked by vendor preparation nor starts Magento services

#### Scenario: Broken dependency preparation
- **WHEN** a required locked dependency install fails or leaves an incomplete cache entry
- **THEN** the tool never runs, the phase is identified, and the CLI exits with a nonzero preparation status rather than claiming the tool failed

### Requirement: Credentials and runtime access boundary
Composer credentials SHALL come only from the executor's validated `$HOME/.composer/auth.json` for vendor preparation, never the executed tool. `exec` SHALL NOT separately mount host HOME, credential files, Docker socket or incidental Git metadata, and SHALL exclude known host runtime files from isolated copies. `--write` intentionally exposes project files, including secrets, and `--git` widens Git access. The CLI SHALL document these limits.

#### Scenario: Private install versus executed environment
- **WHEN** locked-project vendor preparation uses the fixed global credential file and the tool then prints its environment
- **THEN** the tool environment contains neither Composer credential value nor credential file path; no host HOME, auth mount or Docker socket is present

#### Scenario: Known runtime exclusions
- **WHEN** a project contains protected Magento runtime files matching the existing snapshot exclusion catalog
- **THEN** isolated copy and dependency preparation do not read or expose those files; an explicitly writable source mount is documented as access to the consumer project, not presented as a secret sandbox

#### Scenario: Root Composer layout with protected runtime files
- **WHEN** `composer.json` is at the project root and root `auth.json` and `app/etc/env.php` are unreadable, with readable `app/etc/env.php.template` and other versioned templates
- **THEN** isolated source preparation and vendor preparation do not read or copy either secret, reach the tool successfully, and preserve the templates in the isolated source and dependency-build copy

#### Scenario: src or configured subdirectory layout with protected runtime files
- **WHEN** Composer is in `src/` or a configured project subdirectory and its `auth.json` and `app/etc/env.php` are unreadable
- **THEN** those files and the project-root `.env` and `auth.json` are excluded from isolated source and vendor preparation; versioned templates in the selected Composer directory remain available

### Requirement: Default live observability and documentation
`exec` SHALL return bounded stderr transitions only for long applicable stages and a final result or error naming the verified phase, original status, available duration and accessible host log. Native output and detailed progress SHALL remain in the log. M2T diagnostics SHALL omit credentials, arbitrary argv and sensitive environment contents. Help, README and the agent skill SHALL describe examples and access limits without offering a verbose flag.

#### Scenario: Slow non-TTY preparation and failing tool
- **WHEN** a slow preparation and a tool that emits output then fails run with both streams piped
- **THEN** at most bounded stage transitions and an error naming the phase, original status and host log reach the caller; relevant stages and tool output remain in the log and no preparation credentials are printed by M2T

#### Scenario: Image or cleanup failure
- **WHEN** image preparation fails or cleanup encounters an error after the tool ran
- **THEN** the failure summary names the applicable phase and log availability; cleanup never converts an earlier nonzero tool result into success or disguises failed preparation as a tool exit

### Requirement: Hook-provided Git index context
When `--git` is explicitly selected, `exec` SHALL preserve a Git-provided alternate index for the selected Git top-level, including linked worktrees, without mounting an arbitrary host path or granting writes absent both `--write` and `--git`. A missing, external, unsafe or unmappable index SHALL fail before the tool runs rather than silently checking another index.

#### Scenario: Git commit supplies a temporary index
- **WHEN** Git invokes a hook with an alternate index in the selected worktree's Git metadata and `exec --git` runs a Git-aware tool
- **THEN** the tool sees exactly that index and the selected worktree, including spaces in host paths

#### Scenario: Unsafe index or insufficient authority
- **WHEN** `GIT_INDEX_FILE` resolves outside the explicitly selected Git metadata, or the requested operation tries to write Git metadata with only read-only `--git`
- **THEN** the executor does not mount the external path or modify the host index; unsafe mapping fails before running the tool and read-only Git remains read-only

#### Scenario: Ordinary invocation without alternate index
- **WHEN** `exec --git` runs without a Git-provided alternate index
- **THEN** the original delivered index and worktree behavior is unchanged, and `exec` without `--git` still has no Git access

### Requirement: Safe recovery of disposable exec resources
`m2t exec` SHALL make a bounded attempt to recover previously interrupted, verifiably owned disposable exec volumes. It MUST NOT delete a volume on name/prefix alone or remove a cache, an active or possibly used resource, or a legacy volume whose provenance cannot be established. Uncertain and failed decisions SHALL be diagnosable without exposing secrets.

#### Scenario: Proven orphan after abrupt termination
- **WHEN** an earlier exec ends abruptly after creating a proven-owned disposable volume, its invocation is no longer active, the safety grace period has elapsed, and no container references it
- **THEN** a later exec removes that volume within a bounded recovery pass and reports the recovery without requiring manual Docker commands

#### Scenario: Concurrent execution or referenced container
- **WHEN** another invocation is active, or a running or stopped container still references its volume
- **THEN** recovery preserves the volume and does not interfere with the other invocation

#### Scenario: Legacy or ambiguous volume
- **WHEN** a volume has a similar name or an old exec label but lacks trustworthy ownership evidence, or its status cannot be checked
- **THEN** automatic recovery does not remove it and reports a safe diagnostic when relevant

#### Scenario: Unverified creation or changed identity
- **WHEN** volume creation returns an existing or mismatched resource, or a created volume cannot be verified and recorded as owned
- **THEN** neither normal nor interrupted cleanup adopts or removes it; recovery also preserves it without verified ownership evidence

#### Scenario: Cache preservation
- **WHEN** shared vendor caches and per-invocation temporary volumes coexist
- **THEN** automatic recovery leaves all shared vendor caches untouched

#### Scenario: Recovery removal fails
- **WHEN** removal of a proven orphan fails
- **THEN** the CLI reports the failed removal without claiming success or converting an earlier tool/preparation failure into success

### Requirement: Interruption-safe exec finalization
`m2t exec` SHALL attempt bounded cleanup of resources belonging to its invocation on normal and catchable termination, including during preparation, while preserving captured tool output in its host log and the original nonzero failure or conventional interrupt status. An uncatchable termination SHALL be recoverable only under the proven-orphan rules.

#### Scenario: Container name collision or unverified launch
- **WHEN** a different container already uses the intended tool-container name, or Docker launch fails without verifiable identity of a newly created container
- **THEN** exec reports its failure and neither normal nor interrupted cleanup force-removes that container by name

#### Scenario: Verified container interruption
- **WHEN** an interrupted tool has a container whose immutable identity and invocation ownership were verified
- **THEN** cleanup targets that container by its verified identity and preserves any replacement or unrelated container sharing its former name

#### Scenario: Caught signal during preparation
- **WHEN** a catchable termination signal interrupts preparation after a disposable volume has been created
- **THEN** the CLI attempts its own cleanup and returns an interruption status rather than reporting tool success

#### Scenario: Caught signal during a running tool
- **WHEN** a catchable termination signal interrupts an active exec tool
- **THEN** the CLI stops only its own container, attempts cleanup and retains the interruption status and available native output in its persistent log

#### Scenario: Normal failure with cleanup failure
- **WHEN** the launched tool exits nonzero and subsequent cleanup fails
- **THEN** both errors are reported in bounded form and recorded in the log, and the tool's original nonzero exit status remains authoritative

#### Scenario: Verified resource changed before cleanup
- **WHEN** a previously verified volume or container no longer matches its ownership identity at cleanup time
- **THEN** cleanup preserves the current resource and reports the mismatch rather than deleting it, regardless of the original command result
