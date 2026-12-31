# Spec Delta

## MODIFIED Requirements

### Requirement: Verified host package
The consumer SHALL obtain the release installer, host CLI, skills and supporting resources in one GitHub Releases package with a request count independent of the number of files. It SHALL verify the official origin, expected SHA-256, release version, full source revision and corresponding exact package contents before executing downloaded package code.

#### Scenario: Complete release
- **WHEN** a new release includes the CLI, both skills, libraries, Compose definitions, templates, search recipe and license material
- **THEN** one package delivers all required files with the expected bytes and modes without per-file API calls or any dependency on the contents of `main`
- **AND** `skills/m2t-setup/SKILL.md` is required as a regular instruction file alongside the original execution skill and its single runtime

#### Scenario: D3 unsafe or inconsistent package
- **WHEN** the source is unexpected, the download is truncated, the checksum or revision differs, or the package contains missing, duplicate, unexpected, escaping, linked or special entries
- **THEN** verification fails before executing the package, writing outside private staging or activating any part of the candidate

#### Scenario: S2 and S3 Release-specific inventories
- **WHEN** either public entry point selects approved `0.4.3` at `bbb322105900cb0480b5aab035828d6e147677a6` by default or exact pin
- **THEN** it accepts only that original single-skill catalog inventory, with its verified revision-1 policy, catalog matrix revision 1 and Docker-free installation
- **AND** exact supported `0.4.2` and `0.3.0-rc.4` retain their own verified inventories and original eager installation behavior
- **AND** neither a new package missing setup nor an old package with added setup can pass by changing the manifest and recalculating checksums or by falling back to a different inventory

### Requirement: Atomic global activation
M2T SHALL serialize changes to the per-user installation and activate a complete verified version only after its CLI help check succeeds. It SHALL preserve old versions, unrelated skills, projects, shell configuration, caches and run history. Reuse SHALL require verification of the installed files and image metadata. The CLI and managed skills MUST follow the same active version.

#### Scenario: D2 update and repeat
- **WHEN** a user updates from one valid package to a new two-skill package and repeats the update
- **THEN** `$HOME/.local/bin/m2t`, `${XDG_CONFIG_HOME:-$HOME/.config}/opencode/skills/m2t-integration-tests` and `$HOME/.codex/skills/m2t-integration-tests` resolve to the same active package with no duplicate links or duplicate version
- **AND** each agent's adjacent `m2t-setup` resolves to that package's setup skill, even when the previous version shipped only the execution skill
- **AND** commands already running can finish with their original resources

#### Scenario: Concurrent or interrupted activation
- **WHEN** two updates overlap or one is interrupted before activation
- **THEN** new commands see only complete versions and a subsequent update can proceed without discarding the previous version

#### Scenario: Conflict or local failure
- **WHEN** a destination is foreign, installed bytes have changed, the help check fails or link creation fails
- **THEN** the installer returns nonzero, preserves existing entries and removes any new links it created for a failed activation

#### Scenario: S1 Fresh installation
- **WHEN** a verified two-skill release is installed with default or custom absolute XDG paths
- **THEN** the existing command and both skills at both managed agent locations work without extra configuration or downloads and the installer explains fresh-session discovery

#### Scenario: S2 and S3 Deliberate rollback
- **WHEN** an exact supported single-skill pin succeeds after a two-skill release
- **THEN** the original command and execution skill work with the selected release's own resources, with no stale or broken managed setup registrations in the selected locations and no changes to foreign entries
- **AND** interruption after switching leaves a usable release with a documented safe retry, and a subsequent verified upgrade restores both skills

### Requirement: Public availability evidence
The README and installation guides SHALL agree on installation, external update, version selection, prerequisites and recovery. Public availability claims SHALL require real anonymous installation and update evidence from the advertised pipes on disposable Linux amd64 with prerequisites, fresh HOME, XDG and Docker configuration, an initially empty image store and no tokens or GitHub/GHCR login.

#### Scenario: Public channel pending
- **WHEN** either script, an approved release asset, either anonymous pull or a complete real install and update result is unavailable
- **THEN** the README, guides and site retain the pending warning and distinguish simulations, authenticated release tests and public evidence

#### Scenario: Anonymous proof recorded
- **WHEN** both published scripts match their generated artifacts and two suitable approved releases are available
- **THEN** the smoke runs the literal install, selects a different exact version, runs the literal update and repeats it outside a checkout
- **AND** each run requires success for the requested action, the expected active identity, working installed CLI help and the exact set of skills for that release in both agent destinations
- **AND** it verifies both default images by digest anonymously in a distinct acquisition step for catalog packages, preserving historical eager proof
- **AND** sanitized evidence records commands, effective public URLs, statuses, versions, revisions, package checksums, image results, help results and skill paths, with separate fresh-session discovery results for OpenCode and Codex

#### Scenario: False success
- **WHEN** the initial installation selects a different stable than independently expected, an update stays pinned, a required skill is absent or misdirected, or a repeated update produces no fresh completion despite a working CLI
- **THEN** the smoke fails and records the failed stage without certifying availability
