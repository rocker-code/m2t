# global-distribution Specification

## Purpose

Let Linux users install and update one coherent M2T release across worktrees without GitHub or registry credentials, while keeping the previous installation usable on failure.

## Requirements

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

### Requirement: Authorized release preparation
Only a protected version-tag push in `rocker-code/m2t` SHALL qualify. Only current repository admins SHALL create upstream branches or tags, initiate or retry releases, or approve publication. The designated admin SHALL be able to approve their own ready run once through a protected GitHub environment. Publication SHALL require explicit combined authorization and fresh candidate approval. The package SHALL retain MIT terms for M2T-owned code and applicable third-party notices.

#### Scenario: Candidate composition and proof
- **WHEN** checks on the package and both images pass
- **THEN** one waiting state follows a safe summary of tag, revision, candidate, changes, checks, approval code and intended source, image, release and channel writes
- **AND** approval with that code continues automatically using the same bytes without routine failure, local decryption, variable edits or reruns
- **AND** only then may the workflow obtain publication privileges and publish the approved bytes on the admin's behalf
- **AND** release completion and channel changes still require read-only installed consumer proof

#### Scenario: Ordinary validation
- **WHEN** a PR, branch push, manual validation, fork or unprotected tag runs
- **THEN** validation has no publication privileges and performs no publication

#### Scenario: Upstream creation and fork contributions
- **WHEN** a non-admin attempts upstream branch or tag creation under any name or submits a fork PR
- **THEN** upstream creation is denied and fork PRs remain possible with read-only checks, no exposed credentials and no privileged writes

#### Scenario: Revoked or unverifiable authority
- **WHEN** the initiator, current attempt requester or designated approver lacks verifiable identity or current effective repository admin permission at initiation, retry, approval or before any write
- **THEN** the workflow stops before further privileged effects even if an earlier check passed

#### Scenario: Unproven authorization
- **WHEN** policy is missing, unreadable or changed, the environment permits or uses bypass or lacks the designated required reviewer, or approval is rejected, stale, ambiguous or absent
- **THEN** publication is blocked even with a prior review or legacy variable

#### Scenario: Candidate changed or expired
- **WHEN** the run, producing or approving attempt, artifact identity, validity, bytes, tag revision, policy, baseline, fixture, package checksum, source inventory or image digests differ from the authorized record
- **THEN** no further writes occur and a rebuild can never inherit approval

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

### Requirement: Runtime-only stock runner
The stock runner SHALL ship the non-root PHP 8.4 CLI runtime, its Magento extensions, Composer 2 and the existing execution tools and notices. Its distributed layers SHALL exclude the extension installer, C/C++ build toolchain, PHP development files and development packages such as `linux-libc-dev`.

#### Scenario: Runtime works without build dependencies
- **WHEN** the stock runner executes the existing tool and Magento fixtures
- **THEN** PHP modules including Redis and OPcache load with the expected configuration, and Composer, snapshot, database, process control, Git and SSH tools work under the existing access restrictions
- **AND** the image inventory and layer contents confirm the build tools and headers are absent

#### Scenario: Custom coverage image
- **WHEN** an operator needs a coverage driver
- **THEN** the stock image still fails the explicit coverage prerequisite before running the tool
- **AND** a compatible custom image built separately with enabled PCOV passes that prerequisite and runs the existing hook via `M2T_RUNNER_IMAGE`

### Requirement: Candidate attestation subjects
For both images the producer SHALL verify the OCI index binding and require each SPDX and SLSA statement to identify the exact Linux amd64 runtime manifest by SHA-256 before accepting a staged candidate or writing its images. A subject digest alone SHALL NOT establish builder identity.

#### Scenario: New or reused candidate
- **WHEN** a new local export or a digest-preserved copy has intact blobs, one supported runtime, bound attestations and matching statement subjects
- **THEN** reviewers can trace each accepted predicate to that runtime and distinguish the image index and the configuration ID used for scans

#### Scenario: Invalid evidence despite a valid index link
- **WHEN** a required subject is missing, empty, malformed or names a different digest, even alongside a matching subject or another valid statement
- **THEN** validation fails before registry writes and the producer does not repair the attestation or reuse an approval for changed bytes

### Requirement: Evidence for an OS-only search refresh
An OS-only security refresh of Minimum SHALL require a verified package fix, a new immutable recipe revision and comparative evidence that the lightweight runtime is preserved. The producer SHALL stop and report any risk of harmful customization or performance regression.

#### Scenario: Compatible OS correction
- **WHEN** a verified Ubuntu fix is accepted after comparison against the previous recipe
- **THEN** the new recipe and image identities receive fresh review and leave the prior coordinate intact
- **AND** OpenSearch Minimum 3.10.0, archive checksum, jars, bundled JDK, settings, equal 128 MiB default heap, two CPUs, JIT, G1, default caches and empty plugin set remain unchanged

#### Scenario: Unsafe or unproven correction
- **WHEN** a suggested fix would change the distribution or tuning, or measurements are missing, inconclusive or show degradation
- **THEN** the producer retains the original recipe, reports the unresolved risk and withholds qualification pending review

### Requirement: Candidate-specific redistribution and security evidence
Qualification SHALL automatically verify package contents, both OCI graphs, SBOM and provenance subjects, current scans, license coverage, notices and corresponding sources against independently approved evidence. Unresolved obligations SHALL block approval. Raw evidence, private findings, credentials and fixture data SHALL stay out of public output and distribution.

#### Scenario: Review of a complete candidate
- **WHEN** preparing one candidate
- **THEN** private evidence links exact identities, component versions, findings, decisions, terms, notice locations, source delivery, verification and deadlines
- **AND** only safe aggregate changes and approved public identifiers appear in the summary

#### Scenario: Scans succeed with incomplete evidence
- **WHEN** evidence or trusted baseline coverage is missing, a risk is new or changed, a license is unknown, an exception expired or redistribution, attribution or privacy is unresolved
- **THEN** the maintainer receives actionable private review evidence and publication stays blocked

#### Scenario: Corresponding source delivery
- **WHEN** approval permits distribution
- **THEN** the workflow packages and verifies required sources, patches, notices, build instructions and checksums in this repository and confirms anonymous retrieval before distributing corresponding binaries
- **AND** inaccessible, incomplete or mismatched material blocks binary delivery

### Requirement: Stable runner aliases
Only verified stable releases SHALL advance runner `:<major>.<minor>`, `:latest` or GitHub Latest. All versions SHALL require the same verification before completing a GitHub Release with exactly `m2t-<version>.tar.gz` and `m2t-release.json`, preserving existing draft notes.

#### Scenario: Verified prerelease
- **WHEN** a semantic prerelease passes verification
- **THEN** it is published explicitly as prerelease without accessing runner aliases or changing Latest

#### Scenario: Incomplete verification
- **WHEN** scans, approval, package, immutable runner version or short SHA, revision, version, Minimum recipe or digest labels, or consumer proof fail verification
- **THEN** completion and channel writes stay blocked

#### Scenario: Eligible stable release
- **WHEN** a verified stable version encounters only absent, older or already matching channels
- **THEN** only necessary writes occur and the workflow verifies the two assets, release state, Latest and both runner aliases by readback

#### Scenario: Conflicting stable retry
- **WHEN** the same version has a different identity or remote state is ambiguous
- **THEN** the workflow stops before changing either alias or Latest and preserves conflicting assets

#### Scenario: Older stable retry
- **WHEN** a newer channel is already present
- **THEN** the verified exact version may complete without moving either alias or Latest

### Requirement: Recoverable installed consumer verification
After immutable publication a read-only consumer SHALL use the official installer and installed CLI against `rocker-code/m2t-magento-fixture` at the configured full revision. Completion SHALL require verified GraphQL search results and the live Minimum digest for this candidate and attempt.

#### Scenario: Failed proof and recovery
- **WHEN** proof fails after immutable publication
- **THEN** channels and release completion remain pending and a freshly approved retry reuses verified original bytes and matching immutable coordinates, repeating proof

#### Scenario: Partial publication
- **WHEN** a retry encounters interrupted delivery
- **THEN** it verifies existing effects, resumes only missing authorized writes and never replaces immutable coordinates, duplicates assets or rolls channels back

### Requirement: Operator readiness
The operator guide SHALL explain solo setup, replacement of separate authorizations, approval limits, private exceptions, partial recovery and a hosted rehearsal with simulated writes.

#### Scenario: Before enabling combined authorization
- **WHEN** setup or hosted proof of the single approval and safe retries is incomplete
- **THEN** combined publication remains disabled and rehearsal cannot publish

#### Scenario: Independent release access
- **WHEN** direct, team, app or workflow grants could independently publish on an existing tag or the access review is incomplete
- **THEN** the operator documents the exposure and blocks activation and any claim of admin-only enforcement until resolved with the owner
