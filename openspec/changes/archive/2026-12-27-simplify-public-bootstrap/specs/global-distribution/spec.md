# Spec Delta

## MODIFIED Requirements

### Requirement: Public shell entry points
M2T SHALL provide version-controlled POSIX shell scripts supporting `curl -fsSL https://m2t.run/install.sh | sh` and `curl -fsSL https://m2t.run/update.sh | sh` outside a checkout without `gh`, GitHub or Docker login, user tokens or Composer setup. Updates SHALL use the external update script only, with no automatic updates or `m2t update` command.

#### Scenario: D1 clean installation
- **WHEN** a user with the documented prerequisites, an empty HOME and Docker configuration, and no credentials runs the public install command
- **THEN** the host CLI and skill and both public M2T images are installed, the command exits zero and the installed `m2t --help` succeeds outside a project
- **AND** the result identifies the version, revision, image digests, CLI path, any required PATH adjustment and the need for a new agent session

#### Scenario: Failed initial script transfer
- **WHEN** an HTTP error leaves the pipe empty or either script arrives empty or truncated at any byte, including during or after the final invocation
- **THEN** no release request, installer execution or change to the active installation or managed destinations occurs
- **AND** the agent and smoke reject missing completion evidence even if the shell returns zero

#### Scenario: Verified download before execution
- **WHEN** the user chooses the documented download-first alternative
- **THEN** a failed transfer, non-200 response, empty body, incomplete script or wrong mode fails nonzero before execution
- **AND** a complete checked script supports exact `--version` selection, propagates the script status and leaves no transfer files

### Requirement: Actionable failures and credential separation
Installer and verified-download failures SHALL return nonzero with concise English recovery guidance and a safe generic error for unknown causes. Neither output stream SHALL expose credentials, raw remote responses or authentication diagnostics. Public artifact failures SHALL NOT instruct users to log in. Magento dependency requirements and private execution logs SHALL retain their existing behavior.

#### Scenario: Initial pipe fails before installer diagnostics
- **WHEN** curl fails or the shell receives insufficient input to run the installer
- **THEN** the instructions explain the possible zero pipeline status without `pipefail`, require confirmation from this invocation and direct the user to check availability and retry with the verified download

#### Scenario: D3 rate limit or network error
- **WHEN** a download is denied, times out, is rate limited or returns unexpected data containing sensitive text
- **THEN** the user receives a bounded retry or verification action, no sensitive text and no partial activation

#### Scenario: D4 missing Composer prerequisite
- **WHEN** the installed CLI can display help but an initialized project's vendor-dependent test lacks `$HOME/.composer/auth.json`
- **THEN** the operation retains exit 70 and its specific Composer diagnostic in the private execution log with the normal bounded failure report
- **AND** no GitHub token, registry login or alternate credential location is requested

### Requirement: Public availability evidence
The README and installation guides SHALL agree on installation, external update, version selection, prerequisites and recovery. Public availability claims SHALL require real anonymous installation and update evidence from the advertised pipes on disposable Linux amd64 with prerequisites, fresh HOME, XDG and Docker configuration, an initially empty image store and no tokens or GitHub/GHCR login.

#### Scenario: Public channel pending
- **WHEN** either script, an approved release asset, either anonymous pull or a complete real install and update result is unavailable
- **THEN** the README, guides and site retain the pending warning and distinguish simulations, authenticated release tests and public evidence

#### Scenario: Anonymous proof recorded
- **WHEN** both published scripts match their generated artifacts and two suitable approved releases are available
- **THEN** the smoke runs the literal install, selects a different exact version, runs the literal update and repeats it outside a checkout
- **AND** each run requires success for the requested action, the expected active identity, both images by digest, working installed CLI help and both skill destinations
- **AND** sanitized evidence records commands, effective public URLs, statuses, versions, revisions, package checksums, image results, help results and skill paths, with separate fresh-session discovery results for OpenCode and Codex

#### Scenario: False success
- **WHEN** the initial installation selects a different stable than independently expected, an update stays pinned, or a repeated update produces no fresh completion despite a working CLI
- **THEN** the smoke fails and records the failed stage without certifying availability
