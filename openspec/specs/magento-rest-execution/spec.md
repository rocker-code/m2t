# magento-rest-execution Specification

## Purpose

Let developers and agents run native Magento REST tests against an isolated store and verify exactly which tests executed and how they finished.

## Requirements

### Requirement: Native REST selection
`m2t [--worktree <root>] rest <test-path> [--filter <method>] [--resource <acl-id>] [--junit <new-host-file>]` SHALL select one regular `*Test.php` relative to the initialized Magento root. M2T MUST honor the native REST suite boundaries and exclusions, preserve literal names and use the current file contents.

#### Scenario: R1 Select a file or method
- **WHEN** the file belongs to `dev/tests/api-functional/testsuite/` or `app/code/<Vendor>/<Module>/Test/Api/` in the REST suite
- **THEN** the command executes that file or only the exact method and its datasets when filtered
- **AND** the caller can select a project test independently of the compatibility example

#### Scenario: R3 Invalid selection
- **WHEN** the target is missing, unknown, linked, outside the suite, excluded, the suite wrapper, or accompanied by invalid or duplicate options
- **THEN** M2T exits 64 with a concise English correction before provisioning and never expands to another selection

#### Scenario: Discover prerequisites
- **WHEN** a caller runs `m2t rest --help` without a project, Docker or a terminal
- **THEN** help provides the signature, prerequisites, permission limits, evidence and a reproducible example consistent with the installed agent skill and English guides

### Requirement: Effective private REST configuration
REST SHALL use the selected project's `dev/tests/api-functional/phpunit_rest.xml.dist`, native `framework/bootstrap.php`, locked tools and matching v1 functional installation, dump and synthetic template. It MUST verify active `TESTS_WEB_API_ADAPTER=rest`, compatible runtime and a ready private endpoint before accepting execution. It MUST never substitute another adapter, store or configuration.

#### Scenario: R1 Disposable store
- **WHEN** the selected project is prepared
- **THEN** the test process and HTTP server use the same isolated installation and database, with no published ports, developer credentials, writes to host source or production requests
- **AND** only a bounded successful REST readiness check with valid expected JSON permits testing; readiness contributes zero test cases

#### Scenario: Unsafe or unavailable inputs
- **WHEN** required inputs are absent, malformed, ambiguous, unsafe, changed during preparation or inconsistent with the effective adapter, endpoint or runtime
- **THEN** M2T refuses incompatible execution with actionable setup guidance and no fallback
- **AND** missing REST configuration exits 78 and failed endpoint readiness exits 69

### Requirement: Restricted sandbox identity
M2T SHALL grant the disposable sandbox integration no protected resources by default. `--resource` SHALL authorize only one required leaf ACL resource in that store. M2T MUST refuse unverified or broader grants and caller-supplied endpoints, requests, credentials, adapter or runtime overrides.

#### Scenario: Scoped customer group access
- **WHEN** the caller selects `Magento_Customer::group`
- **THEN** the sandbox identity can submit the group request and cannot access an unrelated protected resource
- **AND** omitting the grant cannot silently obtain group access

#### Scenario: Unsafe permission
- **WHEN** a root, wildcard, unknown or non-leaf permission is selected or the effective identity has unexpected grants
- **THEN** execution fails closed before that identity can send a test request

### Requirement: Verified REST result
M2T SHALL exit zero only after a successful process, completed nonempty execution, fresh consistent matching JUnit with positive assertions, requested export, complete private capture and successful cleanup. The bounded English stderr result MUST distinguish selection, setup, execution, assertion and cleanup failures and preserve the primary nonzero status.

#### Scenario: R1 Verified execution and export
- **WHEN** the selected native cases complete successfully
- **THEN** the caller receives an execution ID, proven counts, status, available duration and private log availability; tool output stays off stdout
- **AND** private machine-readable evidence identifies the executed cases, counts and outcome; requested JUnit goes only to a fresh safe host file outside the worktree

#### Scenario: R2 Native failure
- **WHEN** a JSON field assertion fails and the process and fresh evidence agree
- **THEN** M2T preserves native exit 1, identifies the failing selection, retains verified failure evidence and supports requested JUnit export
- **AND** diagnostics and public artifacts omit credentials, headers, sensitive payloads and raw tool output

#### Scenario: R3 Missing or conflicting evidence
- **WHEN** no tests match or the report contains only skipped cases
- **THEN** M2T exits 64 after an otherwise successful process with `No matching tests ran. Check the selected rest target.`
- **WHEN** evidence is missing, stale, malformed, incomplete, duplicated, mismatched or inconsistent with the process
- **THEN** M2T reports an execution error, preserving any native nonzero status and failing with 78 after an otherwise zero exit

### Requirement: Owned disposal and recovery
Each REST invocation SHALL isolate mutable state and reports from other runs, preserve project and Git state, and perform bounded cleanup of its own resources on success, failure or interruption. Uncertain ownership MUST prevent destructive cleanup and reuse.

#### Scenario: Concurrent execution and interruption
- **WHEN** a REST invocation is interrupted during preparation, testing or cleanup alongside another REST or GraphQL invocation
- **THEN** the interrupted invocation cannot pass, a catchable interruption returns 130 absent an earlier failure, and the peer retains its data, files and results
- **AND** a retry starts clean, with scoped recovery guidance for any unresolved resources

#### Scenario: Finalization fails
- **WHEN** cleanup, private capture or safe report publication fails
- **THEN** M2T withholds success, reports the affected phase and preserves any earlier failure, existing destination and available private evidence
