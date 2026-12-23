# Spec Delta

## ADDED Requirements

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

## MODIFIED Requirements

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
