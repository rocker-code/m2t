# e2e-sandbox Specification

## Purpose

Let an AI agent prepare a private Magento backend, supply its host URL to an independent client and control test data across requests and sessions without PHPUnit.

## Requirements

### Requirement: Noninteractive lifecycle results
`m2t [--worktree <path>] e2e up|status|seed|reset|down` SHALL require `--sandbox-id <id>` and support `--json` on every action. Actions SHALL never prompt, run client tests or report test success. JSON mode SHALL emit one bounded object on stdout with `action`, `sandbox_id`, `adapter`, `state`, `result`, `base_url`, `graphql_url`, `exit_code`, `error_code` and `guidance`. Detailed output SHALL stay private.

#### Scenario: Machine-readable result
- **WHEN** a selected action completes
- **THEN** the action and ID are strings, the adapter is its bound name when known, state is `preparing`, `ready`, `failed` or `stopped`, result is `ok` or `error`, and the integer exit code matches the process
- **AND** only a verified ready endpoint has string URLs; unavailable URLs, unknown adapter and inapplicable error fields are null

#### Scenario: Bad request or operational failure
- **WHEN** arguments, project selection, preparation or an operation fail
- **THEN** the command exits nonzero with a stable error code and safe next action, even before a sandbox exists; invalid identifiers are never echoed and unresolvable identity fields are null
- **AND** bounded stderr diagnostics preserve the stage, status and accessible private log path or explicit unavailability; no raw subprocess output, response bodies or secrets reach the caller

### Requirement: One Magento selection per E2E worktree
E2E SHALL treat the canonical Git worktree as the sole project and use its top-level `.m2t/config.json` v1 `magento_root` for the application. An absent configuration or omitted root SHALL select `src`. E2E MUST operate without initialization, PHPUnit sources or functional GraphQL fixtures and MUST NOT discover substitute installations or select nested project configurations.

#### Scenario: Conventional checkout
- **WHEN** a worktree has a valid `src/` installation and either no configuration or only `{"version":1}`
- **THEN** `status` for an unused ID returns `stopped` and `up` with a committed fresh adapter can prepare that installation without writing project settings
- **AND** a compatible repeat keeps the port, seeded data and client mutations

#### Scenario: Checkout root or nested Magento directory
- **WHEN** the top-level configuration selects `.` or `shop/web` and the agent targets the worktree or runs from a module within it
- **THEN** required files and Composer come from that same application, even when another installation or configuration exists below the Git root
- **AND** the existing `up`, `seed`, `status`, `reset` and confirmed `down` commands operate on the same worktree and ID, with ready URLs only after successful host verification

#### Scenario: Explicit selection cannot be used
- **WHEN** the configuration is malformed or unsafe, or the selected root is missing, crosses a checkout boundary, follows a link or lacks a required E2E file, even with a usable `src/` elsewhere
- **THEN** `up` fails before provisioning or changing an installation, with exit 78, a stable reason, actionable English guidance and null URLs in JSON v1
- **AND** no alternate application is tried

### Requirement: Explicit project adapter
`up --adapter <name>` SHALL require a documented, versioned project adapter declaring test installation inputs, configuration and named scenarios. The same interface SHALL support independent Magento projects without core edits, copying files from the first project or requiring PHPUnit configuration. Subsequent actions SHALL use the bound adapter and exact project, canonical worktree and ID.

#### Scenario: Independent projects
- **WHEN** one project supplies a reviewed test dump and another supplies a clean installation and its own scenario
- **THEN** each can prepare, seed and expose its own data through the same commands without invoking PHPUnit

#### Scenario: Invalid selection or unsafe input
- **WHEN** an adapter is missing, unknown, incompatible, escapes its authorized input tree or requests unapproved connections or credentials
- **THEN** M2T refuses it before using those inputs or changing the selected installation, without fallback or retargeting a previous sandbox

### Requirement: Authorized E2E application inputs
E2E SHALL prepare dependencies and the sandbox using only authorized regular files matching the committed revision. The application MUST supply nonempty `composer.json`, `composer.lock`, `app/bootstrap.php`, `bin/magento` and `pub/index.php` relative to the selected root. Adapter and installation paths SHALL remain project-relative, with scenario paths relative to the selected adapter.

#### Scenario: Fresh and dump adapters
- **WHEN** an agent selects `.m2t/e2e/<name>/adapter.json` with Magento outside `src/`
- **THEN** the selected adapter and its declared scenarios remain available and the scenario runs with the selected Magento application as its working directory
- **AND** only dump mode imports the adapter's declared synthetic SQL and test template, including a template inside the selected application, without substituting functional GraphQL inputs

#### Scenario: Magento at the Git root
- **WHEN** the application at `.` contains an ordinary module, another Magento installation, a nested checkout, unrelated adapters and protected or generated files
- **THEN** the ordinary module remains available while other applications, other checkouts, unrelated project settings, undeclared scenarios, credentials, local runtime files, host vendor and generated data are excluded before reading their contents
- **AND** neither an explicit adapter path nor a link can bypass a protected boundary; checkout bytes, modes and ownership remain unchanged on success and failure

#### Scenario: Changed or unreviewed inputs
- **WHEN** a selected application or adapter input is untracked, differs from its committed revision or changes during preparation, or the selected root changes during preparation
- **THEN** E2E refuses the inconsistent selection without publishing a reusable installation or ready URLs

### Requirement: Isolated host endpoint
Each ID SHALL have separate mutable state and a restricted database account. Only HTTP SHALL be published, at `http://127.0.0.1:<port>/` with GraphQL at `/graphql`. Magento and scenario execution SHALL have no external egress by default, access to host credentials or authority to modify the checkout. Auxiliary services SHALL remain unpublished. Integration and functional GraphQL SHALL retain their existing private behavior.

#### Scenario: Concurrent clients
- **WHEN** two IDs run alongside another worktree and a functional GraphQL selection
- **THEN** the E2E URLs use distinct ports, each client sees only its own data, and neighboring containers cannot reach the E2E HTTP listener via the shared database network
- **AND** no external interface, auxiliary port or functional GraphQL endpoint is published

#### Scenario: Source and secret protection
- **WHEN** installation, seeding, recovery or teardown succeeds or fails
- **THEN** checkout content, permissions and ownership remain unchanged and application processes receive only isolated test configuration, never local runtime files, host authentication or server administration authority

### Requirement: Bounded readiness from the host
`up` SHALL wait for verified services, installed application state and a successful GraphQL request through the published host URL under one finite preparation deadline. A timeout SHALL fail with actionable guidance without requiring agent polling. Every transition to ready SHALL verify the endpoint belongs to this sandbox and serves valid GraphQL data.

#### Scenario: Independent client after exit
- **WHEN** `up` succeeds and the CLI exits
- **THEN** another host process can use the returned GraphQL URL and subsequent requests retain its changes

#### Scenario: False positive
- **WHEN** a port is open but the probe redirects, returns HTTP 200 with GraphQL errors, lacks requested store data or reaches an unverified listener
- **THEN** M2T withholds readiness and URLs and fails if valid readiness cannot be established within the deadline

#### Scenario: Preparation timeout
- **WHEN** admission, dependency work, service startup, installation or probing exhausts the total budget
- **THEN** the caller receives a bounded nonzero `timeout` failure with null URLs and safe recovery instructions
- **AND** the expired operation cannot publish late success, mutate a different selection or cause another owner's resources to be stopped

### Requirement: Compatible reuse and observation
Repeated compatible `up` SHALL retain the URL, scenario and client mutations without reinstall, source import, upgrade or unnecessary full reindex. `status` SHALL observe the exact selection without provisioning, refreshing, resetting or deleting it. Missing, stale or conflicting proof SHALL never authorize reuse. Compatibility of dependencies and installed state MUST include the normalized Magento root.

#### Scenario: Resume across sessions
- **WHEN** an agent checks an absent, actively preparing or verified serving sandbox by ID
- **THEN** it receives respectively `stopped`, `preparing` or `ready`, with the same URLs only in the ready case and no change to scenario data

#### Scenario: Stale state
- **WHEN** preparation was abandoned, ownership is ambiguous, backing state is inconsistent or the published binding no longer matches
- **THEN** M2T reports failure with recovery guidance and no usable endpoint, preserving unverified resources

#### Scenario: Changed installation inputs
- **WHEN** another adapter or incompatible installation revision is requested for an existing ID
- **THEN** `up` fails with a fresh-ID or authorized recreation option and preserves the existing data

#### Scenario: Same ID and identical files at a different root
- **WHEN** a healthy sandbox exists and the worktree selects another valid root with identical application and Composer files
- **THEN** `up`, `status`, `seed` and `reset` for that ID return `incompatible` with exit 78, null URLs and recovery guidance before disturbing the original listener or data
- **AND** restoring the original selection allows verified reuse of the original port and data; a new ID can independently serve the new selection

### Requirement: Scoped scenarios and recovery
`seed --scenario <name>` SHALL apply only a declared scenario to the selected ready sandbox. `reset` SHALL restore its verified installed pre-seed baseline, including consistent search, indexes, mutable files, caches, sessions and queues, without reinstalling a valid environment. Mutations SHALL serialize and exclude HTTP access to partially updated data.

#### Scenario: Unknown scenario
- **WHEN** a requested scenario is absent
- **THEN** seed fails before any scenario write and a previously healthy sandbox remains usable

#### Scenario: Successful seed and reset
- **WHEN** a client reads seeded data, mutates it, repeats compatible `up`, resets and seeds again
- **THEN** the mutation survives `up`, reset removes both seed and client changes and invalidates old sessions, and the repeated scenario reproduces the original observable result

#### Scenario: Partial write or failed recovery
- **WHEN** seed or reset fails after mutation begins or is interrupted
- **THEN** status, repeated up and further seed cannot report ready or serve partial data until successful recovery
- **AND** an unverifiable baseline blocks reset with scoped recreation guidance and cannot be replaced with the current dirty data

### Requirement: Idempotent scoped teardown
`e2e down --yes` SHALL quiesce and remove only verified resources of the selected ID, release its port and return `stopped` even on a repeat after successful removal. `--dry-run` SHALL preview without mutation. Missing consent SHALL fail without interaction. All mutating actions SHALL enforce ownership, admission and per-ID locking. Changes to application settings MUST NOT change the owner or prevent confirmed retirement of verified resources.

#### Scenario: Repeat while neighbors serve
- **WHEN** an agent confirms down twice on one owned ID
- **THEN** its listener is gone, the second call succeeds without recreating anything and neighboring IDs, other scopes, shared infrastructure, caches and evidence remain intact

#### Scenario: Unsafe or incomplete cleanup
- **WHEN** the target is busy, ownership changes or a database cannot be retired
- **THEN** the action fails safely, preserves active or uncertain resources and retains sufficient information to retry incomplete removal of the same selection

#### Scenario: Retire after a root change
- **WHEN** an existing ready sandbox's application selection changes or becomes invalid and the owner requests `down --dry-run`
- **THEN** the verified target remains visible in the preview alongside the selection failure, with no usable URLs or mutation
- **AND** a separately authorized `down --yes` can retire that exact worktree and ID without loading the current application, leaving other IDs and worktrees intact
