# Spec Delta

## MODIFIED Requirements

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

### Requirement: Default live observability and documentation
`exec` SHALL return bounded stderr transitions only for long applicable stages and a final result or error naming the verified phase, original status, available duration and accessible host log. Native output and detailed progress SHALL remain in the log. M2T diagnostics SHALL omit credentials, arbitrary argv and sensitive environment contents. Help, README and the agent skill SHALL describe examples and access limits without offering a verbose flag.

#### Scenario: Slow non-TTY preparation and failing tool
- **WHEN** a slow preparation and a tool that emits output then fails run with both streams piped
- **THEN** at most bounded stage transitions and an error naming the phase, original status and host log reach the caller; relevant stages and tool output remain in the log and no preparation credentials are printed by M2T

#### Scenario: Image or cleanup failure
- **WHEN** image preparation fails or cleanup encounters an error after the tool ran
- **THEN** the failure summary names the applicable phase and log availability; cleanup never converts an earlier nonzero tool result into success or disguises failed preparation as a tool exit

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
