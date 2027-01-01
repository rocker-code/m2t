# magento-static-execution Specification

## Purpose

Let developers and agents check one current PHP file with Magento's native strict-types test and determine exactly what ran.

## Requirements

### Requirement: Explicit native static selection
`m2t [--worktree <root>] static [--testsuite <name>] [--junit <new-host-file>] <Magento-relative-file.php>` SHALL run only `Magento\Test\Php\LiveCodeTest::testStrictTypes` from one exact suite in the selected project's `dev/tests/static/phpunit.xml.dist`. The default name SHALL be `PHP Coding Standard Verification`. M2T MUST preserve literal names and paths and reject unsupported requests without substituting another selection.

#### Scenario: S1 Default and explicit suite
- **WHEN** an initialized project uses the default name or the caller explicitly names a compatible renamed suite with spaces
- **THEN** M2T selects that suite and treats the single regular PHP source as added for this rule, including its uncommitted contents
- **AND** the result identifies the rule without suggesting full-suite coverage

#### Scenario: S3 Invalid target
- **WHEN** the file is missing, unsafe, outside the Magento root or of the wrong type, the name is unknown, duplicated or incompatible, or an unsupported option is requested
- **THEN** the command refuses the selection with exit 64 and a concise English correction without running a substitute test

#### Scenario: Discover the command
- **WHEN** a caller requests `m2t static --help` without Docker or a project
- **THEN** help succeeds and identifies the default, rule, required file, prerequisites and example consistent with the CLI reference, agent guidance and English documentation

### Requirement: Isolated and effective file input
Static SHALL use the current project, verified compatible runner, installed locked tools, native configuration and bootstrap without host PHP or application services. It MUST verify that the effective native file list after filtering and exclusions contains exactly the requested file. It MUST protect source, Git state, credentials, other executions and reusable dependencies during preparation, execution and recovery.

#### Scenario: S3 Unprovable input
- **WHEN** an added-file list competes with the selection, exclusion rules are unverifiable, the target is excluded or snapshot inputs drift
- **THEN** M2T fails closed even if the native test could assert successfully against an empty list

#### Scenario: S1 Missing prerequisite
- **WHEN** configuration, bootstrap, a required autoloader, extension, locked package or compatible runtime is unavailable
- **THEN** M2T identifies a setup failure with corrective guidance and withholds a test verdict

#### Scenario: Interrupted or repeated execution
- **WHEN** a run fails or is interrupted and another invocation uses the same environment
- **THEN** only owned processes and invocation scratch are cleaned, uncertain ownership blocks reuse, and a retry uses fresh source, lists and reports
- **AND** project code runs without host credentials, the Docker socket or writable host source

### Requirement: Verified static outcome
Static SHALL return zero only after exact selection, successful process completion, fresh consistent JUnit with one matching case and one passing assertion, successful requested export, cleanup and complete private capture. It SHALL distinguish setup, execution and assertion failures, preserve primary nonzero status, and bound stderr to safe diagnostics, proven counts, execution ID, available duration and log availability.

#### Scenario: S2 Known violation
- **WHEN** the native assertion reports the selected file missing `strict_types=1`
- **THEN** the result identifies the file and rule, preserves the native failure exit and retains private evidence accessible by execution ID
- **AND** requested JUnit records the actual class, method, count and failure without sending raw tool output to the terminal

#### Scenario: S3 Conflicting evidence
- **WHEN** the report is missing, stale, malformed, empty, skipped, incomplete, duplicated, mismatched or contradicts the process
- **THEN** M2T reports a nonzero selection or execution error without claiming a verified assertion outcome
- **AND** empty selection guidance includes `No matching tests ran. Check the selected static target.`

#### Scenario: Safe report publication
- **WHEN** the caller requests JUnit
- **THEN** M2T publishes verified evidence only to a fresh host file outside the worktree, preserving existing destinations and refusing unsafe paths
- **AND** export, logging or cleanup failure prevents success and preserves any earlier failure
