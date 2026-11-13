# environment-diagnostics Specification

## Purpose

Provides safe, actionable local diagnostics for the m2t CLI, its dependencies and managed resources without changing the environment or guessing ownership.

## Requirements

### Requirement: Read-only doctor command and context
The CLI SHALL provide `m2t doctor` with optional global `--worktree <path>`, perform diagnostic observations without host or Docker mutations, and produce useful global results without a Magento checkout. An invalid explicit path SHALL be reported, not silently replaced by the current directory.

#### Scenario: No Magento project
- **WHEN** an operator runs `m2t doctor` outside a Magento checkout without `--worktree`
- **THEN** the command reports global installation and Docker checks and marks project-specific checks not applicable without creating resources

#### Scenario: Selected project
- **WHEN** an operator runs `m2t --worktree <path> doctor` with a valid Magento worktree, or runs `m2t doctor` inside one
- **THEN** project-specific diagnostics refer only to that canonical worktree and do not trigger an installation, build, pull or cleanup

#### Scenario: Invalid explicit path
- **WHEN** `--worktree` names a missing path or a path without the expected Magento worktree layout
- **THEN** the command reports the invalid selection with an actionable correction instead of diagnosing another worktree

### Requirement: Prerequisite and credential diagnosis
Doctor SHALL distinguish CLI, Docker, Compose v2, daemon, runner-image source/availability and fixed-HOME Composer credential presence. It SHALL never read, print, hash or transmit credentials, or accept `COMPOSER_AUTH`, `M2T_COMPOSER_AUTH_FILE` or alternate Composer/XDG paths. File presence/readability does not prove JSON validity or Composer access. Doctor SHALL not require Python 3 or prepare vendor. A missing image SHALL NOT trigger a pull/build or imply registry authentication failure.

#### Scenario: Docker unavailable
- **WHEN** Docker, Compose v2 or the daemon is unavailable
- **THEN** doctor identifies the failed prerequisite, recommends a safe concrete action and marks Docker-dependent checks unavailable rather than healthy or empty

#### Scenario: Image not cached
- **WHEN** the configured or locally derived runner-image reference is not present locally
- **THEN** doctor reports local image unavailability and its source category without printing the reference, and advises the normal image setup path without attempting a pull, build or registry authentication

#### Scenario: Credential availability
- **WHEN** a Magento project is selected and `$HOME/.composer/auth.json` is a regular readable file, absent/unreadable, or only legacy override/alternate paths are supplied
- **THEN** doctor reports fixed-file presence only for the readable candidate, otherwise a safe warning to configure the fixed HOME file; it never opens/parses the file, claims validity or reports a legacy source as available

### Requirement: Conservative managed-resource report
Doctor SHALL distinguish M2T-labeled active/busy instances, reusable caches, disposable exec resources and possible leftovers using existing ownership and liveness evidence. It SHALL report uncertain or incomplete evidence as uncertain, never label a prefix match alone as owned or an unverified resource as safely removable.

#### Scenario: Active instance and reusable cache
- **WHEN** M2T-labeled instances are running or locked and a vendor cache exists
- **THEN** doctor reports the instance as active/busy and the cache as reusable or indeterminate, not as disposable debris

#### Scenario: Potentially orphaned exec volume
- **WHEN** an M2T-labeled disposable exec volume has no associated container but available evidence cannot rule out an in-progress invocation or prove its lifecycle
- **THEN** doctor reports a possible leftover with a safe inspection recommendation and does not call it a proven orphan or remove it

#### Scenario: Missing or inconsistent ownership evidence
- **WHEN** an unlabeled similarly named resource, inaccessible Docker state, or ambiguous lock/label evidence is encountered
- **THEN** doctor makes no safe-to-delete claim, preserves the resource and clearly distinguishes unknown from an observed empty inventory

### Requirement: Actionable human report and statuses
Doctor SHALL display a readable per-check status, explanation or safe next action, and summary; return 0 only when applicable essential prerequisites are healthy, and nonzero for essential failure or inconclusive assessment, with documented exit status meanings. It SHALL NOT expose arbitrary Docker inspect output, credential values or private runtime logs.

#### Scenario: Untrusted image and resource identifiers
- **WHEN** an image reference, Docker label/name, selected path, configured credential path or probe error contains a secret sentinel or control characters
- **THEN** both output streams contain only fixed status/action text, approved source categories and aggregate counts, never the injected value or raw probe output

#### Scenario: Healthy installation
- **WHEN** every applicable essential check succeeds and optional resource observations show no blocking problem
- **THEN** doctor returns 0 with a clear summary and no proposed destructive action

#### Scenario: Failed or inconclusive assessment
- **WHEN** an essential prerequisite fails or cannot be checked reliably
- **THEN** doctor returns a documented nonzero status, names the affected check and a safe next action, while continuing independent checks where possible
