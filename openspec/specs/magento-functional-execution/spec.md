# magento-functional-execution Specification

## Purpose

Let people and agents run one native Magento storefront test against a disposable installation and verify the shopper's interaction and visible result.

## Requirements

### Requirement: One guest storefront selection
`m2t [--worktree <root>] functional <target> [--junit <new-host-file>]` SHALL accept exactly `M2tStorefrontProductTest` or one regular `app/code/<Vendor>/<Module>/Test/Mftf/Test/*Test.xml` relative to the initialized Magento root. The file MUST declare one matching test with literal guest navigation, a click and a subsequent visible text assertion scoped to an element.

#### Scenario: Select current project content
- **WHEN** the user selects a supported XML file in a modified or nested application
- **THEN** M2T preserves path and name literally, runs the selected current content and never substitutes the supplied journey or expands the selection

#### Scenario: F3 Invalid target
- **WHEN** selection is missing, unknown, linked, escaping, ambiguous, a glob, a reserved name collision, unsafe or outside the supported XML subset, or options are invalid or repeated
- **THEN** M2T exits 64 with an English correction before provisioning

#### Scenario: Discover the command
- **WHEN** a caller requests `m2t functional --help` without a project, Docker, credentials or terminal
- **THEN** checkout and installed commands exit zero with focused stdout, empty stderr and the same prerequisites, permissions, subset and example as the English guides and agent instructions

### Requirement: Locked native generation
M2T SHALL prepare a fresh generation workspace from the selected lock, controlled settings and exactly the selected XML. It MUST verify executable versions, generate one native MFTF case and execute that generated case with the locked test runner. Source, Git state, configuration and shared dependencies MUST remain unchanged.

#### Scenario: F1 Generate twice
- **WHEN** the same target runs twice with matching inputs
- **THEN** each run independently generates the same case identity and ordered actions without inheriting prior output, alternate definitions, project automation settings or credentials

#### Scenario: Unsafe preparation
- **WHEN** inputs change after selection, installed tools conflict with the lock, generation fails or effective discovery is incomplete or ambiguous
- **THEN** the command fails with setup or generation guidance and never executes an unverified case

### Requirement: Confined headless execution
Functional SHALL use a fresh tenant, matching synthetic data and an on-demand, immutable Linux amd64 browser and driver pair. Storefront and browser readiness MUST be bounded and separate from test execution. The browser MUST have access only to the job's storefront through a fixed origin, with no published ports, credentials, checkout, administrative access or direct route to application services.

#### Scenario: F1 Verified shopper action
- **WHEN** the supplied test runs against the pinned catalog
- **THEN** a headless browser opens search results for `Joust`, clicks the visible `Joust Duffle Bag` product link and verifies visible SKU `24-MB01` on the product page in that session

#### Scenario: Destination rejected
- **WHEN** navigation, redirects, scripts or subresources attempt to leave the sandbox or reach local control endpoints
- **THEN** access is blocked before the destination is reached and a forbidden navigation cannot yield a pass

#### Scenario: F2 Readiness timeout
- **WHEN** the browser session or storefront cannot become ready within its deadline
- **THEN** M2T identifies the failing service, exits 69 and proceeds to owned disposal without claiming execution

#### Scenario: Installed upgrade
- **WHEN** a user installs the preceding catalog release anonymously and updates to the Functional release
- **THEN** both verified installations remain usable with their own CLI and skills, and only a Functional invocation can acquire the pinned browser
- **AND** incompatible image, platform or observed browser or driver identity prevents use

### Requirement: Attributable Functional verdict
Success SHALL require zero native exit, confirmed completion, fresh consistent single-case evidence, a real browser interaction and positive visible assertion proof, successful private capture, requested export and disposal. Execution MUST leave stdout empty and provide bounded English stderr with stage or outcome, execution ID when allocated, proven counts, available duration and private log guidance.

#### Scenario: Machine-readable result
- **WHEN** a verified success or assertion failure completes
- **THEN** private machine-readable evidence binds job, execution, target, native identity, inputs, runtime, observed steps, actual counts, report and outcome
- **AND** requested sanitized JUnit is published atomically to a fresh safe file outside the checkout without raw output, paths, secrets, page content or screenshots

#### Scenario: F2 Wrong visible value
- **WHEN** the selected visible assertion fails with matching native failure and process evidence
- **THEN** M2T identifies the assertion stage and selected test and preserves native exit 1 through cleanup

#### Scenario: F3 No matching tests
- **WHEN** a zero exit accompanies a valid empty or skipped-only report
- **THEN** M2T exits 64 with `No matching tests ran. Check the selected functional target.`

#### Scenario: F3 Unverifiable execution
- **WHEN** evidence is missing, stale, malformed, partial, duplicated, mismatched or inconsistent with process or browser observations
- **THEN** M2T reports execution or evidence failure, preserving native nonzero status or returning 78 after zero, without asserting a verified test verdict

### Requirement: Owned Functional disposal
M2T SHALL isolate and dispose of its browser, channels, processes, writable store, database tenant and generation scratch on success, failure and catchable interruption. Recovery MUST require verified ownership and quiescence and preserve peers, shared infrastructure, external E2E adapters and private evidence.

#### Scenario: F2 Interrupted with an active peer
- **WHEN** a Functional execution is interrupted during startup, execution or cleanup
- **THEN** bounded disposal preserves any earlier failure or returns 130 and a concurrent selection retains its store, generated files and results
- **AND** retry uses fresh state

#### Scenario: Incomplete finalization
- **WHEN** export, capture or cleanup fails or resource identity or inactivity is uncertain
- **THEN** the command withholds success, identifies the phase, preserves the first failure, existing files and uncertain resources and provides scoped recovery guidance
