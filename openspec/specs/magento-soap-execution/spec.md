# magento-soap-execution Specification

## Purpose

Let developers and agents verify native Magento SOAP operations against a disposable store and distinguish configuration, WSDL, transport and test failures.

## Requirements

### Requirement: Native SOAP selection
`m2t [--worktree <root>] soap <test-path> [--filter <method>] [--resource <acl-id>] [--junit <new-host-file>]` SHALL run one regular `*Test.php` relative to the initialized Magento root. The command MUST preserve literal paths, case and current test contents and honor the native SOAP suite boundaries.

#### Scenario: Select a file or method
- **WHEN** the caller selects an included file in `dev/tests/api-functional/testsuite/` or `app/code/<Vendor>/<Module>/Test/Api/`
- **THEN** M2T selects that file or the exact filtered method including its datasets, independently of the compatibility example

#### Scenario: S3 Invalid target
- **WHEN** the selection is missing, unknown, linked, escaping, excluded, a glob, the suite wrapper or in the GraphQL subtree, or options are invalid or repeated
- **THEN** M2T exits 64 with a useful English correction before provisioning and never widens the selection

#### Scenario: Discover the command
- **WHEN** an operator requests `m2t soap --help` without a project, Docker or terminal
- **THEN** the installed and checkout commands explain usage, prerequisites, permissions, evidence and a reproducible example consistent with English documentation and agent guidance

### Requirement: Effective SOAP environment
M2T SHALL use the selected project's `dev/tests/api-functional/phpunit_soap.xml.dist`, native `framework/bootstrap.php`, locked development tools and matching v1 functional installation, synthetic dump and template. It MUST verify the active SOAP adapter, SOAP extension, runtime, tenant and private endpoint without falling back to another configuration, adapter or store.

#### Scenario: S1 Private execution
- **WHEN** the test starts
- **THEN** PHPUnit and HTTP share the isolated installation and database, with `TESTS_WEB_API_ADAPTER=soap`, disabled WSDL caching, no published ports and no developer credentials

#### Scenario: Unsafe setup
- **WHEN** SOAP support is missing, configuration is ambiguous or unsafe, inputs change during preparation, or effective settings or runtime conflict
- **THEN** execution fails with actionable setup guidance before incompatible use; missing SOAP XML or extension exits 78

### Requirement: Least privilege SOAP access
The disposable integration SHALL have no protected grants by default. `--resource` MUST authorize at most one required installed leaf ACL resource. M2T MUST verify effective grants before protected WSDL retrieval and confine access to the selected disposable store.

#### Scenario: S1 Scoped integration
- **WHEN** the user selects `Magento_Customer::group`
- **THEN** only that protected grant is effective for WSDL and operation access and an unrelated protected request is denied
- **AND** omitting the grant prevents the protected group operation

#### Scenario: Unsafe identity or destination
- **WHEN** a root, wildcard, unknown or broader grant, replacement identity, custom token, adapter, endpoint, request or runtime override is supplied, or safe credential isolation cannot be verified
- **THEN** M2T refuses the unsafe use without sending credentials to an unverified destination or retrying with greater privileges

### Requirement: Verified WSDL and operation
M2T SHALL require a fresh, bounded sandbox WSDL and a real SOAP operation with a response exercised by the selected native test. The client MUST use the verified document and matching private SOAP 1.2 destination. Service readiness and permission checks MUST contribute no test evidence.

#### Scenario: S1 Operation succeeds
- **WHEN** a native test calls the service
- **THEN** execution evidence binds the selected adapter, validated WSDL and operation exchange to this invocation
- **AND** a successful probe, cached schema, unrelated assertion or WSDL fetch alone cannot establish success

#### Scenario: S2 Broken or unsafe WSDL
- **WHEN** the selected WSDL location is broken or the document is invalid, excessive, redirected, externally referenced or advertises an unsafe binding or address
- **THEN** M2T reports an actionable WSDL error, exits nonzero and withholds success without following unsafe references or issuing the operation

#### Scenario: Transport failure
- **WHEN** the endpoint is unavailable or the operation times out or redirects
- **THEN** M2T stops within a bounded time and identifies the transport failure separately from WSDL and assertion failures; service unavailability before PHPUnit exits 69

### Requirement: Verified SOAP verdict
M2T SHALL exit zero only after successful process completion, consistent nonempty fresh JUnit with positive assertions, SOAP execution proof, requested export, complete private capture and successful cleanup. It MUST keep stdout empty during execution, bound English stderr and protect credentials, headers, payloads and raw diagnostics from disclosure.

#### Scenario: Verified result
- **WHEN** execution completes successfully
- **THEN** stderr reports status, execution ID, proven counts, available duration and private log availability
- **AND** private machine-readable evidence identifies cases, counts and outcome; requested sanitized JUnit is published atomically only to a fresh safe file outside the worktree

#### Scenario: Native assertion fails
- **WHEN** the process and fresh matching report prove a SOAP response assertion failure
- **THEN** M2T identifies the failed selection, preserves native exit 1 and makes the verified failure available for sanitized export

#### Scenario: S3 No proof
- **WHEN** a zero exit accompanies a valid empty or skipped-only selection
- **THEN** M2T exits 64 with `No matching tests ran. Check the selected soap target.`
- **WHEN** evidence is missing, stale, malformed, partial, duplicated, mismatched or inconsistent with the process
- **THEN** M2T reports an execution error, preserving a native nonzero exit or returning 78 after zero

### Requirement: Owned SOAP disposal
Every SOAP invocation SHALL isolate mutable state, preserve source and Git state and perform bounded owned cleanup after success, failure or interruption. Uncertain ownership or liveness MUST prevent deletion and reuse.

#### Scenario: Interrupted peer
- **WHEN** preparation, testing or cleanup is interrupted alongside a SOAP, REST or GraphQL job
- **THEN** the interrupted job cannot pass, returns 130 for a catchable interruption absent an earlier failure and leaves peer state and results intact
- **AND** retry uses fresh state and unresolved resources receive scoped recovery guidance

#### Scenario: Finalization fails
- **WHEN** export, capture or disposal fails
- **THEN** the CLI reports the affected phase, withholds success and preserves earlier nonzero status, existing files and available private evidence
