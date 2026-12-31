# global-distribution Specification

## Purpose

Let Linux users install and update one coherent M2T release across worktrees without GitHub or registry credentials, while keeping the previous installation usable on failure.

## Requirements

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
Only admins SHALL create upstream branches or tags of any name. After deliberate setup, creation of a protected semantic version tag by push in `rocker-code/m2t` SHALL be the sole manual authorization for normal publication. Approval of a published version for installer selection SHALL mean tag authorization and verification of the existing release record.

#### Scenario: Candidate composition and proof
- **WHEN** a new eligible tag passes tests and the exact package and images verify
- **THEN** publication proceeds automatically without an actor permission lookup, policy reader, reviewer, code, variable edit, local decryption or routine rerun
- **AND** only the publication stages receive their required write privileges, with completion and channel writes gated by installed consumer proof

#### Scenario: Ordinary validation
- **WHEN** a PR, branch push including a merge to main, manual validation, fork or unprotected tag runs
- **THEN** validation has no publication privileges and performs no publication

#### Scenario: Upstream creation and fork contributions
- **WHEN** an external contributor creates a branch and version tag in a fork and submits a PR
- **THEN** upstream creation remains restricted to admins, the fork tag cannot publish upstream and the PR can pass the required read-only `test` without persisted checkout credentials, release secrets or privileged jobs

#### Scenario: Revoked or unverifiable authority
- **WHEN** the original protected creation event or its live upstream tag target cannot be verified on a first attempt or retry
- **THEN** no further publication writes occur even if an earlier attempt passed

#### Scenario: Unproven authorization
- **WHEN** tag authorization is disabled or a legacy policy, approval or manual dispatch is offered without a qualifying push
- **THEN** the workflow cannot publish

#### Scenario: Invalid event or failed preparation
- **WHEN** the event is a deletion, forced push, update or invalid version, or tests or build fail
- **THEN** publication cannot start

#### Scenario: Candidate changed or expired
- **WHEN** the live tag disappears or moves, the workflow or checkout differs from the tagged revision, or run, artifact origin, validity, bytes, package checksum or image identities fail verification
- **THEN** the workflow stops before any further publication write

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
- **THEN** each accepted predicate is traceable to that runtime, distinct from the image index and configuration ID

#### Scenario: Invalid evidence despite a valid index link
- **WHEN** a required subject is missing, empty, malformed or names a different digest, even alongside a matching subject or another valid statement
- **THEN** validation fails before registry writes and the producer neither repairs the attestation nor substitutes changed bytes

### Requirement: Evidence for an OS-only search refresh
An OS-only security refresh of Minimum SHALL require a verified package fix, a new immutable recipe revision and comparative evidence that the lightweight runtime is preserved. The producer SHALL stop and report any risk of harmful customization or performance regression.

#### Scenario: Compatible OS correction
- **WHEN** a verified Ubuntu fix is accepted after comparison against the previous recipe
- **THEN** the new recipe and image identities receive fresh review and leave the prior coordinate intact
- **AND** OpenSearch Minimum 3.10.0, archive checksum, jars, bundled JDK, settings, equal 128 MiB default heap, two CPUs, JIT, G1, default caches and empty plugin set remain unchanged

#### Scenario: Unsafe or unproven correction
- **WHEN** a suggested fix would change the distribution or tuning, or measurements are missing, inconclusive or show degradation
- **THEN** the producer retains the original recipe, reports the unresolved risk and withholds qualification pending review

### Requirement: Stable runner aliases
Only verified stable releases SHALL advance runner `:<major>.<minor>`, `:latest` or GitHub Latest. All versions SHALL require the same verification before completing a GitHub Release with exactly `m2t-<version>.tar.gz` and `m2t-release.json`, preserving existing draft notes.

#### Scenario: Verified prerelease
- **WHEN** a semantic prerelease passes verification
- **THEN** it is published explicitly as prerelease without accessing runner aliases or changing Latest

#### Scenario: Incomplete verification
- **WHEN** package, immutable runner version or short SHA, revision, version, Minimum recipe or digest labels, or consumer proof fail verification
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

#### Scenario: Public delivery
- **WHEN** publication and any eligible channel changes finish
- **THEN** success requires anonymous retrieval and verification of both assets and pulls of both official images by digest for the exact version
- **AND** a failed readback reports incomplete delivery without undoing previous writes or claiming public installation evidence

### Requirement: Recoverable installed consumer verification
After immutable publication a read-only consumer SHALL use the official installer and installed CLI against `rocker-code/m2t-magento-fixture` at the configured full revision. The non-root runner SHALL have read-only access to the tracked project inputs while the host checkout stays private and Git metadata and fetch credentials remain inaccessible to the runner. Completion SHALL require verified GraphQL search results and the live Minimum digest for this candidate and attempt.

#### Scenario: Private checkout with a distinct runner identity
- **WHEN** the installed CLI starts GraphQL verification under a different user from the checkout owner
- **THEN** the runner can traverse the mounted project and read its configuration and nested inputs during revalidation
- **AND** the runner cannot write the project or read its Git metadata or fetch credentials, and unrelated host users cannot traverse the private parent

#### Scenario: Failed proof and recovery
- **WHEN** proof fails after immutable publication
- **THEN** channels and release completion remain pending and an authorized retry of the original tag run reuses verified original bytes and matching immutable coordinates, repeating proof

#### Scenario: Partial publication
- **WHEN** a retry encounters interrupted delivery
- **THEN** it verifies existing effects, resumes only missing authorized writes and never replaces immutable coordinates, duplicates assets or rolls channels back

### Requirement: Operator readiness
The operator guide SHALL explain minimum one-time setup, the protected creation boundary, migration, deferred checks, simulated verification and recovery. Operators SHALL keep old approval protections intact until deliberate migration.

#### Scenario: Before enabling combined authorization
- **WHEN** the operator still uses the legacy combined approval workflow
- **THEN** the guide requires retaining its approval protections and explains why removing a reviewer cannot migrate that workflow

#### Scenario: Before enabling tag authorization
- **WHEN** setup is incomplete or only legacy approval settings change
- **THEN** unattended publication remains disabled and rehearsal cannot publish
- **AND** the guide explains how to check all-name admin creation restrictions, version immutability and bypass grants before enabling the new workflow

#### Scenario: Independent release access
- **WHEN** direct, team, app or workflow grants could independently publish on an existing tag or the access review is incomplete
- **THEN** the operator documents the exposure and blocks activation and any claim of admin-only enforcement until resolved with the owner

### Requirement: Release integrity and disclosure
The release SHALL retain M2T MIT terms and applicable third-party licenses and attribution. The maintainer guide SHALL describe identifying and satisfying actual redistribution obligations outside automation. Secrets, fixture details and raw logs SHALL remain private.

#### Scenario: No qualification infrastructure
- **WHEN** preparing, reporting or retrying delivery
- **THEN** no release scanner, signed baseline, per-component decision, private review report, blanket source inventory, dedicated source branch or personal offline diagnostic key is required
- **AND** summaries describe checks performed without claiming vulnerability scanning or redistribution clearance

### Requirement: Authenticated release downloads
Release jobs SHALL negotiate downloads by GitHub endpoint, authenticate only the initial API request, keep signed URLs private and close download responses. Metadata reads SHALL retain JSON decoding and reject unexpected pagination.

#### Scenario: Original Actions archives
- **WHEN** publication recovers package and images, or consumer verification or completion recovers the package, including on an authorized retry
- **THEN** the first GET to `actions/artifacts/{id}/zip` uses the original producer's ID for that role and a GitHub API media type, never `application/octet-stream`
- **AND** the job follows the 302 without forwarding Authorization and streams the ZIP in bounded chunks to recover the exact encrypted payload

#### Scenario: Invalid recovery
- **WHEN** the build or live artifact identity fails verification, the artifact is missing or expired, the download fails, or the ZIP, member or ciphertext fails validation
- **THEN** the job stops before using that payload or making any further publication write, without rebuilding or substituting artifacts

#### Scenario: Existing Release assets
- **WHEN** completion checks an existing draft or published asset via `releases/assets/{id}`
- **THEN** it requests `application/octet-stream` and compares the exact bytes returned directly (200) or after a redirect (302) without forwarding Authorization to storage
- **AND** matching assets are reused and conflicting assets stop further writes without replacement

### Requirement: Distinct release variants
Each validation and protected build SHALL derive the unique image set from the candidate's validated policy, separate local coordinates by variant and revision, and build or verify each owned Linux amd64 image once per context.

#### Scenario: B1 Runtime inspection
- **WHEN** policy revision 2 selects php83, php84 and php85 across the three supported bases
- **THEN** each non-root runtime passes checks for its PHP minor, required extensions, limits, Composer 2.10, tools, notices and runtime-only contents without host PHP or bundled PHPUnit

#### Scenario: B2 Shared services
- **WHEN** profiles share opensearch3 and upstream services
- **THEN** one Minimum runtime passes archive integrity and startup checks and each shared ID resolves to one digest, with DB, broker and cache supplied upstream

### Requirement: Complete release image catalog
Each new package SHALL carry a checksum-covered schema 2 catalog bound to the full release revision with exactly one trusted immutable Linux amd64 reference per selected ID. Publication MUST verify the complete candidate before writes and verify public images before completion.

#### Scenario: B3 Invalid evidence
- **WHEN** any ID is missing, duplicated, unexpected or empty, schema is unknown, repository, platform, digest, label or attestation disagrees, or smoke or required security checks fail
- **THEN** the candidate fails without advertising a partial catalog or advancing channels

#### Scenario: B4 Isolated validation and protected retry
- **WHEN** ordinary validation runs or an eligible protected tag retries interrupted publication
- **THEN** validation has no publication access and only the protected run can resume missing writes from verified original artifacts with unchanged tag, revision and coordinates
- **AND** delivery success requires anonymous verification of both assets and every selected digest, with any failure reported as incomplete

### Requirement: Transitional installed evidence
The release SHALL preserve schema 1 approval, legacy pair verification and the installed 2.4.9 proof while exposing all matrix targets independently.

#### Scenario: B5 Installed candidate
- **WHEN** a catalog package is installed and the pinned GraphQL fixture runs
- **THEN** the PHP 8.4 runner and live Minimum match the approved pair and the receipt binds this attempt to the full candidate even if image acquisition occurs during initialization
- **AND** a wrong live identity or stale receipt blocks completion and existing supported releases remain installable

### Requirement: Combined Minimum security recipe qualification
The producer SHALL use a new immutable recipe revision for the combined Ubuntu and `transport-grpc` Guava security correction, preserving `3.10.0-m2t.1` and the separate OS-only contract. It SHALL verify Ubuntu package fixes, verify the official Minimum 3.10.0 archive against its existing checksum and limit JAR changes to a compatible upstream Guava JRE build and its required failureaccess companion. Each replacement SHALL have an independently reviewed pinned checksum.

#### Scenario: Corrected image
- **WHEN** the candidate image is inspected and rescanned
- **THEN** the fixed packages, exactly one corrected Guava JRE and its matching failureaccess in the affected module are present and the targeted vulnerabilities are resolved
- **AND** other JARs, bundled JDK, settings, equal 128 MiB default heap, two CPUs, JIT, G1, default caches and empty plugin set remain unchanged

#### Scenario: Integrity failure
- **WHEN** any checksum fails or an expected original JAR is absent or ambiguous
- **THEN** the build fails before producing a usable replacement image

#### Scenario: Independent comparison
- **WHEN** the revised recipe is proposed for qualification
- **THEN** an independent comparison against the previous recipe must demonstrate preserved startup, memory, stability, search and indexing performance and Magento integration and GraphQL compatibility
- **AND** missing, inconclusive or degraded results, unresolved blockers or unsafe customization prevent qualification and require reporting the risk while retaining the prior coordinate

### Requirement: Release-specific Magento policy verification
New packages SHALL use the reviewed Magento policy schema 2 revision 2 and catalog schema 2 with integer `matrix_revision` 2. Both public scripts MUST verify the complete expected policy and catalog for the approved release version and full source revision before executing downloaded code. An archive MUST NOT select its own verification rules.

#### Scenario: V9 Download the original catalog release
- **WHEN** install or update selects approved `v0.4.3` at `bbb322105900cb0480b5aab035828d6e147677a6` by exact pin or as the latest stable
- **THEN** both entry points accept its original policy schema 1 revision 1 and complete schema 2 catalog with `matrix_revision` 1 after full package verification
- **AND** installation remains free of Docker calls and preserves that release's exact-version behavior

#### Scenario: V9 Upgrade an installed catalog release
- **WHEN** a verified `v0.4.3` installation updates to the new policy, repeats the update or explicitly rolls back
- **THEN** the active CLI and skills switch together to the selected verified package, preserving the old installation and project files
- **AND** the new package resolves `2.4.8-p4` as `m248`; a rollback restores the original policy

#### Scenario: V9 Reject unauthorized combinations
- **WHEN** the old catalog policy is offered for another version or commit, the new policy is offered for the original `v0.4.3`, or any policy field, fixture, variant, catalog revision or type disagrees with the reviewed release
- **THEN** verification fails before package dispatch even if archive checksums are consistent, without falling back to an older inventory
- **AND** a failed update or damaged prior installation leaves the active installation in place
