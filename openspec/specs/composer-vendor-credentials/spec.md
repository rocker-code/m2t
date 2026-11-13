# composer-vendor-credentials Specification

## Purpose
Provides a predictable, private credential prerequisite for M2T operations that prepare Composer dependencies, independent of the chosen worktree and cache state.

## Requirements

### Requirement: Fixed credential source for vendor operations
Vendor-dependent `test` (including manifest and resume), `unit`, `graphql` and locked-project `exec` SHALL read credentials only from the executor's `$HOME/.composer/auth.json`; neither old override variables nor Composer/XDG/project paths SHALL act as fallback. Python 3 SHALL be an explicit prerequisite for this validation; no host PHP or Composer SHALL be required.

#### Scenario: First build across worktrees
- **WHEN** two worktrees need dependency builds and the executing user's fixed credential file contains valid JSON
- **THEN** each build uses that file without a per-command export or a credential copy into either worktree

#### Scenario: Legacy overrides and alternate locations
- **WHEN** the fixed file is absent but `COMPOSER_AUTH`, `M2T_COMPOSER_AUTH_FILE`, `COMPOSER_HOME`, an XDG path or a project-local `auth.json` supplies credentials
- **THEN** vendor-dependent commands reject the missing fixed file rather than reading any alternate source

#### Scenario: Repository-owned CI consumers
- **WHEN** benchmark or GraphQL-example CI prepares its existing Composer secret in the executing runner's fixed HOME with private permissions
- **THEN** cold and warm vendor-dependent invocations use only that file, and the credential file is removed after the job even if a test fails

### Requirement: Early prerequisite on both cold and warm paths
Vendor-dependent operations SHALL validate the existence, readability and JSON format of the fixed file on every invocation, before image, vendor-cache or service preparation, including a complete cache or resumed batch. Failure SHALL exit nonzero with setup guidance, without changing the vendor cache or starting services; it SHALL NOT disclose file contents or credential values.

#### Scenario: Warm cache without file
- **WHEN** the compatible vendor cache exists but the fixed file is missing
- **THEN** the operation fails before cache inspection/build or service setup and explains how to configure `$HOME/.composer/auth.json`, preserving the cache

#### Scenario: Malformed or unreadable file
- **WHEN** the fixed file is malformed JSON or cannot be read by the executing user
- **THEN** preparation stops with a distinct safe explanation and nonzero status, without displaying its contents or mutating caches

#### Scenario: Validator unavailable in source checkout
- **WHEN** a vendor-dependent command runs without Python 3 available on its host
- **THEN** it exits before environment preparation with a clear prerequisite error rather than silently accepting unvalidated credentials; vendor-independent commands remain usable

### Requirement: Credential preflight preserves bounded exec orphan recovery
Full-path `exec` SHALL retain #36's bounded, identity-checked recovery after Docker availability and before credential validation, even if auth is absent or invalid. Recovery and its minimal invocation receipt/lock are not vendor preparation. An auth failure SHALL NOT create a new disposable volume or prepare image, source, vendor, cache or tool; it SHALL remain nonzero regardless of recovery outcome.

#### Scenario: Proven orphan and missing auth on full-path exec
- **WHEN** an eligible, verifiably owned disposable volume from an interrupted exec exists and a later locked-project full-path `exec` has no fixed credential file
- **THEN** bounded recovery removes that orphan under the existing identity, grace, lock and no-container-reference rules before the credential error is returned; no new disposable volume, image, source copy, vendor/cache preparation or tool execution occurs, and the credential error remains nonzero

#### Scenario: Uncertain orphan and missing auth on full-path exec
- **WHEN** a candidate is active, referenced, ambiguous, beyond the seven-day recovery window or cannot be checked, and the fixed credential file is missing or invalid
- **THEN** recovery preserves the candidate with a safe diagnostic where relevant, leaves shared vendor caches untouched and reports the credential failure without claiming recovery succeeded

### Requirement: Builder-only secret confinement
Credentials SHALL be passed only to an ephemeral vendor builder when a build is necessary. A cached invocation SHALL not pass them to containers. Neither execution containers, logs, process arguments, snapshots, installed images nor persistent volumes SHALL contain the credential or copied file.

#### Scenario: Build and execution
- **WHEN** a valid fixed file is used for a cold vendor build followed by test or `exec` execution
- **THEN** only the dependency builder receives the credential; the executing tool, cache, snapshot, logs and image expose neither credential values nor file contents

#### Scenario: Warm cache
- **WHEN** the vendor cache is complete and the fixed file validates
- **THEN** the cache is reused without creating a credential-bearing builder or exposing the credential to the runner

### Requirement: Independent operations do not require Composer credentials
Commands that do not need Composer vendor preparation SHALL operate without the credential file. A locked-project `exec` that follows the full dependency path remains vendor-dependent until a separately delivered independent path applies; #35 SHALL NOT classify arbitrary tools as independent.

#### Scenario: CLI help and diagnostics
- **WHEN** the fixed credential file is absent and the user requests `m2t --help`, `status` or an available `doctor`
- **THEN** those commands do not require Composer authentication; doctor may warn about the missing fixed file but never requires Python 3 or reads its contents

#### Scenario: Lockless exec and separate fast path
- **WHEN** a lockless `exec` needs no vendor build, or strict unselected `exec -- php -v` uses the independent path delivered by #38
- **THEN** no Composer credential file is required; a locked-project command still on the full vendor path requires the file

#### Scenario: Explicit selector disables PHP-version fast path
- **WHEN** a locked project runs `exec -- php -v` with `--worktree`, `--composer-dir`, `--write`, `--git` or coverage, including supplied empty selectors
- **THEN** the strict runner-only fast path is not taken and the existing full-path validation applies; a valid vendor-dependent invocation requires the fixed credential file, while invalid selector values retain their usage errors
