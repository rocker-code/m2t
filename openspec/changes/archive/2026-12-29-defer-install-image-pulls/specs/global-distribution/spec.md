# Spec Delta

## MODIFIED Requirements

### Requirement: Public shell entry points
M2T SHALL provide version-controlled POSIX shell scripts supporting `curl -fsSL https://m2t.run/install.sh | sh` and `curl -fsSL https://m2t.run/update.sh | sh` outside a checkout without `gh`, GitHub or Docker login, user tokens or Composer setup. Updates SHALL use the external update script only, with no automatic updates or `m2t update` command.

#### Scenario: D1 clean installation
- **WHEN** a user with an empty HOME installs a catalog release without Docker, credentials, Magento, PHP or Composer
- **THEN** the host CLI, global skills and verified metadata are installed, the command exits zero and installed `m2t --help` succeeds outside a project
- **AND** the result identifies the version, revision, package checksum, default image digests, CLI path, any required PATH adjustment, next project step and need for a new agent session

#### Scenario: Failed initial script transfer
- **WHEN** an HTTP error leaves the pipe empty or either script arrives empty or truncated at any byte, including during or after the final invocation
- **THEN** no release request, installer execution or change to the active installation or managed destinations occurs
- **AND** the agent and smoke reject missing completion evidence even if the shell returns zero

#### Scenario: Verified download before execution
- **WHEN** the user chooses the documented download-first alternative
- **THEN** a failed transfer, non-200 response, empty body, incomplete script or wrong mode fails nonzero before execution
- **AND** a complete checked script supports exact `--version` selection, propagates the script status and leaves no transfer files

### Requirement: Verified public image pair
For catalog releases M2T SHALL verify the complete approved catalog, required compatibility profiles and embedded references before activation. It SHALL verify each managed image on acquisition or reuse before execution. The default PHP 8.4 runner and Minimum SHALL match the approved pair. Supported historic packages SHALL retain their published verification and eager downloads.

#### Scenario: I1 Install, reinstall and update
- **WHEN** either entry point selects a catalog package using existing flags or defaults
- **THEN** setup performs no Docker calls, pulls, builds, service starts, project discovery or version prompts

#### Scenario: I2 Supported migration and pin
- **WHEN** a verified single-runner installation upgrades to a catalog release
- **THEN** the global command and skills switch together without changing unrelated PATH entries, project files, sandboxes or caches
- **AND** exact supported historical pins still verify and execute the original installer including its Docker prerequisites and eager pulls

#### Scenario: I3 Incomplete or interrupted update
- **WHEN** the checksum, catalog, required profile mapping, recipe, embedded reference or prior installation fails verification, or activation is interrupted before switching
- **THEN** the operation fails and the previous command remains usable with its original resources, without treating incomplete packages as historical

#### Scenario: I4 Standalone PHP tool
- **WHEN** a user invokes help, version or read-only diagnostics then explicitly runs a project-independent PHP tool without an override
- **THEN** only the tool may acquire an image and it uses only the documented php84 default

#### Scenario: I5 Next project use
- **WHEN** an installed project command needs images after an update
- **THEN** it resolves required references against the active release again, reuses verified local matches and fetches only missing required digests
- **AND** a change confined to an unrelated profile causes no download for an unchanged warm selection and no automatic pruning occurs

#### Scenario: Reused search recipe
- **WHEN** the published Linux amd64 search runtime was built at an earlier revision with the same verified recipe and upstream checksum
- **THEN** runtime verification accepts the paired search digest alongside the exact runner digest

#### Scenario: D3 failed image verification
- **WHEN** a required pull fails, a digest belongs to another repository, an image has the wrong origin or platform, the runner revision differs, or the search recipe or runtime digest disagrees
- **THEN** the affected command fails safely before using that image, even on cache hits, without fallback or changing the active installation

#### Scenario: User-selected runtime image
- **WHEN** `M2T_RUNNER_IMAGE` is set during installation
- **THEN** official metadata is still verified and the override remains a runtime choice without being changed or saved by the installer

### Requirement: Public availability evidence
The README and installation guides SHALL agree on installation, external update, version selection, prerequisites and recovery. Public availability claims SHALL require real anonymous installation and update evidence from the advertised pipes on disposable Linux amd64 with prerequisites, fresh HOME, XDG and Docker configuration, an initially empty image store and no tokens or GitHub/GHCR login.

#### Scenario: Public channel pending
- **WHEN** either script, an approved release asset, either anonymous pull or a complete real install and update result is unavailable
- **THEN** the README, guides and site retain the pending warning and distinguish simulations, authenticated release tests and public evidence

#### Scenario: Anonymous proof recorded
- **WHEN** both published scripts match their generated artifacts and two suitable approved releases are available
- **THEN** the smoke runs the literal install, selects a different exact version, runs the literal update and repeats it outside a checkout
- **AND** each run requires success for the requested action, the expected active identity, working installed CLI help and both skill destinations
- **AND** it verifies both default images by digest anonymously in a distinct acquisition step for catalog packages, preserving historical eager proof
- **AND** sanitized evidence records commands, effective public URLs, statuses, versions, revisions, package checksums, image results, help results and skill paths, with separate fresh-session discovery results for OpenCode and Codex

#### Scenario: False success
- **WHEN** the initial installation selects a different stable than independently expected, an update stays pinned, or a repeated update produces no fresh completion despite a working CLI
- **THEN** the smoke fails and records the failed stage without certifying availability
