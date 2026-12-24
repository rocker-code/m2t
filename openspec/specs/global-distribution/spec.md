# global-distribution Specification

## Purpose

Let Linux users install and update one coherent M2T release across worktrees without GitHub or registry credentials, while keeping the previous installation usable on failure.

## Requirements

### Requirement: Public shell entry points
M2T SHALL provide version-controlled POSIX shell scripts for `https://m2t.run/install.sh` and `https://m2t.run/update.sh`. The documented commands SHALL work outside a checkout without `gh`, GitHub or Docker login, user tokens or Composer setup. Updates SHALL use the external update script only, with no automatic updates or `m2t update` command.

#### Scenario: D1 clean installation
- **WHEN** a user with the documented prerequisites, an empty HOME and Docker configuration, and no credentials runs the public install command
- **THEN** the host CLI and skill and both public M2T images are installed, the command exits zero and the installed `m2t --help` succeeds outside a project
- **AND** the result identifies the version, revision, image digests, CLI path, any required PATH adjustment and the need for a new agent session

#### Scenario: Failed initial script transfer
- **WHEN** either documented command receives an HTTP failure, an empty response or an incomplete script
- **THEN** the command exits nonzero and leaves the active installation and managed destinations unchanged

### Requirement: Single release selection
Each invocation SHALL resolve one approved published release of `rocker-code/m2t` on GitHub. By default it SHALL select the latest approved stable release. Both scripts SHALL accept `--version` for an exact published version, including a prerelease. An invalid or unavailable selection SHALL fail without substituting another version.

#### Scenario: Moving aliases and newer prereleases
- **WHEN** `main` has advanced, the runner's `latest` points to a prerelease and the user omits `--version`
- **THEN** both entry points select the stable GitHub Release and keep its exact package and image identities even if another release appears during transfer

#### Scenario: Explicit stable or prerelease
- **WHEN** the user supplies `--version 1.2.0` or `--version 1.3.0-rc.1` and the corresponding approved release exists
- **THEN** the installer uses only the corresponding `v1.2.0` or `v1.3.0-rc.1` release

#### Scenario: Unusable release
- **WHEN** a selector is malformed, a release is missing, a draft, unapproved or incompatible, or its assets are missing or ambiguous
- **THEN** the operation exits nonzero with safe guidance and preserves the active version, including when a cached image or older package exists

### Requirement: Verified host package
The consumer SHALL obtain the release installer, host CLI, skill and supporting resources in one GitHub Releases package with a request count independent of the number of files. It SHALL verify the official origin, expected SHA-256, release version, full source revision and package contents before executing downloaded package code.

#### Scenario: Complete release
- **WHEN** a release includes the CLI, skill, libraries, Compose definitions, templates, search recipe and license material
- **THEN** one package delivers all required files with the expected bytes and modes without per-file API calls or any dependency on the contents of `main`

#### Scenario: D3 unsafe or inconsistent package
- **WHEN** the source is unexpected, the download is truncated, the checksum or revision differs, or the package contains missing, duplicate, unexpected, escaping, linked or special entries
- **THEN** verification fails before executing the package, writing outside private staging or activating any part of the candidate

### Requirement: Verified public image pair
Install and update SHALL pull and verify the official `ghcr.io/rocker-code/m2t-runner` and `ghcr.io/rocker-code/m2t-opensearch` by their release digests before activation, even with a warm cache. The runner SHALL match the package revision and identify the same search runtime digest and recipe. Installation SHALL start no sandbox services.

#### Scenario: Reused search recipe
- **WHEN** the published Linux amd64 search runtime was built at an earlier revision with the same verified recipe and upstream checksum
- **THEN** the installer accepts the paired runtime digest and preserves it for search operations alongside the exact runner digest

#### Scenario: D3 failed image verification
- **WHEN** a pull fails, a digest belongs to another repository, an image has the wrong origin or platform, the runner revision differs, or the search recipe or runtime digest disagrees
- **THEN** the operation fails without switching versions, including when only the second image fails

#### Scenario: User-selected runtime image
- **WHEN** `M2T_RUNNER_IMAGE` is set during installation
- **THEN** both official images are still verified and the override remains a runtime choice without being changed or saved by the installer

### Requirement: Atomic global activation
M2T SHALL serialize changes to the per-user installation and activate a complete verified version only after its CLI help check succeeds. It SHALL preserve old versions, unrelated skills, projects, shell configuration, caches and run history. Reuse SHALL require verification of the installed files and image metadata.

#### Scenario: D2 update and repeat
- **WHEN** a user updates from one valid package to another and repeats the update
- **THEN** `$HOME/.local/bin/m2t`, `${XDG_CONFIG_HOME:-$HOME/.config}/opencode/skills/m2t-integration-tests` and `$HOME/.codex/skills/m2t-integration-tests` resolve to the same active package with no duplicate links or duplicate version
- **AND** commands already running can finish with their original resources

#### Scenario: Concurrent or interrupted activation
- **WHEN** two updates overlap or one is interrupted before activation
- **THEN** new commands see only complete versions and a subsequent update can proceed without discarding the previous version

#### Scenario: Conflict or local failure
- **WHEN** a destination is foreign, installed bytes have changed, the help check fails or link creation fails
- **THEN** the installer returns nonzero, preserves existing entries and removes any new links it created for a failed activation

### Requirement: Actionable failures and credential separation
Distribution failures SHALL return nonzero with concise English recovery guidance and a safe generic error for unknown causes. Neither output stream SHALL expose credentials, raw remote responses or authentication diagnostics. Public artifact failures SHALL NOT instruct users to log in. Magento dependency requirements and private execution logs SHALL retain their existing behavior.

#### Scenario: D3 rate limit or network error
- **WHEN** a download is denied, times out, is rate limited or returns unexpected data containing sensitive text
- **THEN** the user receives a bounded retry or verification action, no sensitive text and no partial activation

#### Scenario: D4 missing Composer prerequisite
- **WHEN** the installed CLI can display help but an initialized project's vendor-dependent test lacks `$HOME/.composer/auth.json`
- **THEN** the operation retains exit 70 and its specific Composer diagnostic in the private execution log with the normal bounded failure report
- **AND** no GitHub token, registry login or alternate credential location is requested

### Requirement: Authorized release preparation
Only an authorized version-tag release SHALL qualify a package for distribution. Qualification SHALL bind the reviewed package checksum and full revision to the two proved image digests. It SHALL preserve the read-only installed consumer search proof before alias promotion and the existing publication restrictions. The package SHALL carry MIT terms for M2T-owned code and preserve applicable third-party notices.

#### Scenario: Candidate composition and proof
- **WHEN** preparing a release candidate
- **THEN** the review covers the package and both images, excludes private fixtures, dumps, credentials, tokens and authentication files, and checks third-party redistribution obligations
- **AND** missing review, failed search proof or a changed package or image identity prevents approval and promotion

#### Scenario: Ordinary validation
- **WHEN** a pull request, `main` push or manual validation runs
- **THEN** packaging and simulated checks require no publishing rights and publish no images or releases

### Requirement: Public availability evidence
The README and installation guides SHALL agree on installation, external update, version selection, prerequisites and recovery. Public availability claims SHALL require real anonymous installation and update evidence from the documented commands with disposable HOME and Docker configuration and an initially clean image store.

#### Scenario: Public channel pending
- **WHEN** the domain, release asset or either anonymous pull is unavailable
- **THEN** documentation identifies the pending proof and records simulated results separately from authenticated release tests without announcing availability

#### Scenario: Anonymous proof recorded
- **WHEN** an authorized public channel is available
- **THEN** the proof records the effective URLs, commands, version, revision, package checksum, image digests, exit statuses, working CLI and skill destinations for install and repeated update without credentials
