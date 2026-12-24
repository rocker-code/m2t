# Design

## Context

See [proposal.md](proposal.md) for the scope of #77. At `a33a4db`, both shell scripts fetch `scripts/install.py` from `main` through `gh`. That installer pulls a runner tag, requests the Git tree and each skill blob, then records the paired search digest without pulling it. The current `REQUIRED` list includes resources absent from `v0.2.2`. The installer and the selected package can therefore disagree before the CLI runs.

`scripts/release-images.py` already produces a full revision, runner digest, search runtime digest and separate search index. `runner-image.yml` restricts publication to version-tag pushes, tests the candidate with an authorized fixture, and checks a receipt before moving aliases. `scripts/smoke-released-search.sh` uses credentials; it cannot establish anonymous access. The release metadata inspected for `v0.2.2` had no uploaded assets. Anonymous registry access checks for both repositories returned HTTP 401. The domain is registered; serving the scripts and real anonymous proof remain pending.

## Goals / Non-Goals

**Goals:** Keep one verified host package and one image pair together from the authorized candidate through activation. Use the same verification and activation path for both shell entry points and the release consumer. Allow complete offline simulation with controlled responses.

**Non-Goals:** No new release authority, hosting, visibility changes, signing infrastructure, automatic updates, legacy release conversion or changes to Magento credentials. The existing alias promotion policy and source-checkout builds remain independent of the public installer.

## Decisions

### 1. Separate the versioned entry points from release selection

The official origin serves reviewed versions of `scripts/install.sh` and `scripts/update.sh` at the two `m2t.run` HTTPS paths. Route configuration belongs to the domain operator. Both scripts accept no selector or a single `--version <version>` and select their own mode. Keep the POSIX entry points compatible with `sh` and `dash`. Package the same small verification logic in both entry points and test parity. Keep release-specific installation logic inside the selected archive.

Document one command per mode that completes the initial HTTPS transfer into private temporary storage, checks a nonempty complete script with the expected final marker, and runs it only on success. Clean up the owned temporary files and propagate failure. A bare `curl | sh` can report success for an empty download; `pipefail` alone still permits execution before the transfer completes. The outer script is trusted through the controlled HTTPS origin. Its completion check detects truncation, not publisher identity.

Use the public [GitHub Releases API](https://docs.github.com/en/rest/releases/releases) for `rocker-code/m2t`:

| Input | Resolution |
| --- | --- |
| No selector | Resolve `/repos/rocker-code/m2t/releases/latest` once. Require a published, approved stable version with no prerelease suffix or prerelease flag. |
| `--version 1.2.0` | Resolve `/repos/rocker-code/m2t/releases/tags/v1.2.0` and require that exact published version. |
| `--version 1.3.0-rc.1` | Use the exact tag endpoint and require matching prerelease metadata. |

Use the existing release version grammar, without the tag's leading `v` in the documented argument. Reject malformed, repeated or unknown arguments before network access. The release operator designates the latest approved stable GitHub Release; a prerelease must never become the public default. Pin the returned release, asset IDs and tag commit for the invocation. Resolve the exact Git tag to a full commit, including annotated tags with bounded resolution. A branch name or `target_commitish` alone cannot establish the revision. Fail closed on absent or contradictory metadata, including pre-channel releases. Neither `main` nor a Docker alias participates in selection.

### 2. Publish one host package and a small approval record

Proposed v1 asset names and fields below are conventions for implementation. Keep them identical across the producer, verifier, fixtures and operator guide.

| Artifact | Contract |
| --- | --- |
| `m2t-<version>.tar.gz` | One package with `install.py`, `distribution.json`, `skills/m2t-integration-tests/`, M2T's `LICENSE` and applicable notices. The skill contains the CLI, libraries, Compose files, templates and complete search recipe. |
| `distribution.json` inside the archive | Schema version, release version, full revision, runner digest reference, search runtime digest reference and recipe, plus the path, size, permitted mode and SHA-256 of every other file. |
| `m2t-release.json` beside the archive | Approval record emitted after the candidate passes review and consumer proof. Includes schema version, tag, full revision, package name, byte count, package SHA-256 and the exact runner and search runtime references. Contains no private fixture or CI data. |

Build once from reviewed tracked paths at the tagged commit. Check a positive inventory of distributable files, including the current Python helpers and all CLI resources. Fail review on new unclassified files. Exclude the source runner tree, unrelated skills, tests, dumps, credentials, build caches and private evidence. Check MIT attribution for M2T code and review the actual package, runner components, OpenSearch, bundled JDK and base-image terms and notices. Preserve the existing provenance, SBOM and license/security checks. Block qualification on unresolved composition or rights.

The alternative of embedding the CLI in the runner would require extracting host files from a container. A repository archive would expose unrelated files. Separate release assets keep Docker responsible for images, avoid per-file requests and let the approval record bind the exact bytes tested without hashing itself.

### 3. Verify before executing packaged code

Use the existing host Python 3 prerequisite in isolated mode for the bootstrap checks. No `gh`, external Python packages or user credentials are needed. Require the official repository endpoints, one uploaded asset of each expected name, positive bounded sizes and valid SHA-256 digests from the release metadata. Permit only bounded HTTPS redirects to expected GitHub asset origins. Never follow an arbitrary URL supplied by a manifest. Verify the approval record against release metadata, then match its tag, revision, package digest and size to the pinned release and downloaded bytes.

Inspect archive members in private staging before materializing them. Enforce bounded entry counts and expanded size, normalized relative paths, unique names, approved roots and regular files with expected modes. Reject traversal, absolute paths, links, devices, unexpected entries, missing mandatory resources and duplicate metadata keys. Check the inventory, sizes, hashes and manifest identity before executing the verified `install.py`. Preserve `--mode install|update` internally. No public argument can bypass verification or supply a candidate path.

Use bounded timeouts and fixed English messages by stage, with a generic retry message for unknown errors. Capture transport and Docker output, including pull errors. Keep raw bodies, headers, signed URLs, credentials, tracebacks and untrusted metadata out of both streams. Preserve actionable local conflict and PATH guidance. Update the official image failure path in `image.sh` and related troubleshooting text so a failed public pull never asks for registry login.

### 4. Verify both images and reuse atomic activation

Pull both pinned references from the approved record even when cached. Inspect each by its exact reference and check repository, digest, Linux amd64 platform, source and kind. Require the runner's full revision and version, `m2t.search.image` and `m2t.search.recipe` to agree with the release. Verify search version, recipe tree and upstream checksum using the same rules as `search_runtime.py`. An unchanged recipe can come from an earlier commit. Use the search **runtime** digest; the index is retained separately for provenance. Preserve the runtime `manifest.json` shape consumed by search (`search.image` and `search.recipe`), plus `runner-image` and `search-image`.

Retain `scripts/install.py`'s HOME/XDG checks, installation lock, immutable `versions/<revision>-<runner-digest-hex>` directories, stable links and single replacement of `active`. Validate existing directories against the expected content and modes before reuse, retaining the narrow regular Python cache exception. Perform the staged `--help` check and link conflict checks before switching. Roll back only links created by the failed attempt. A successful pull can leave cached image data after a later failure; never prune the user's cache. An explicit runtime override still wins at execution time.

### 5. Keep release authority and public proof separate

```text
Authorized tag: reviewed inputs --> exact image pair + candidate archive
                                            |
                                            v
                       read-only installed Magento search proof
                                            |
                                  matching receipt + checks
                                            |
                       +--------------------+--------------------+
                       v                                         v
               existing alias gate                  approved release files
                                                                 |
                                            separately authorized publication
                                                                 |
                                                  anonymous install + update
```

Pass the candidate archive and its expected SHA-256 through the existing release evidence handoff. The isolated release consumer takes the pinned candidate from the authorized run, verifies the same package and image identities and exercises the official installer before the public release exists. Keep the existing fixture checks, installed CLI GraphQL test, JUnit, run verification and running search container correlation. Extend the promotion receipt to bind the package SHA-256 alongside revision and both digests. Require composition review, scan results and a matching receipt before preparing the public approval record or promoting aliases. A different archive requires new proof.

Prepare only the reviewed archive and public approval record for the release operator. Retain the existing `contents: read` and job-specific package permissions. Adding an automated GitHub Release writer would require additional authority. No workflow in this change creates a public release or changes visibility. Ordinary validation uses synthetic inputs and stubs. A separate anonymous test from the real URLs has no fixture, GitHub tokens, Docker credentials, Composer file, cached images or override variables. A successful authenticated candidate test cannot satisfy that check.

## Risks / Trade-offs

- **Trusted endpoints:** HTTPS and SHA-256 detect corruption and inconsistent artifacts. A compromised official publisher could replace matching data. Independent signatures remain outside this decision.
- **Public access or rate limits:** Resolve metadata a bounded number of times and download one archive and one small record. On denial, throttling or incomplete publication, preserve `active` and report a retry action.
- **Larger first installation:** Pulling OpenSearch eagerly catches private or unavailable images before activation. The old test explicitly skips that pull. Replace the expectation while preserving the rule that `unit` and `exec` never provision search.
- **Overlapping OpenSpec history:** The open `global-m2t-distribution` change for #31 assumes private GitHub access and `main`. No canonical `global-distribution` spec exists yet. Recheck the baseline before synchronization; reconcile the overlapping requirements if #31 lands first. Do not archive the old private contract over the public one.

## Migration Plan

1. Prepare and simulate D1-D4 using the real shell entry points, package format and host CLI. Keep public verification explicitly pending in repository documentation while the endpoints or assets are unavailable.
2. For a separately authorized rollout, hand the operator the reviewed artifacts, release metadata and script routing contract. Record the effective URLs, commands, version, revision, checksum and digests before testing the public channel. No deployment or publication is authorized by #77.
3. Once available, record a clean anonymous install, exact selection, update and repeated update, CLI help and skill destinations before announcing support. Record fresh-session discovery independently for each agent.
4. On failure, retain the last verified active version and prevent any availability claim. For local recovery, follow the existing documented atomic restoration of a known-good version with no concurrent updater. Any public channel rollback requires separate operator authorization.
