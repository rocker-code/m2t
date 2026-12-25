# Proposal

## Why

[Issue #77](https://github.com/rocker-code/m2t/issues/77) asks for a global M2T installation that works without GitHub, GHCR or Composer credentials. The current installer requires `gh`, fetches the skill one file at a time and combines an installer from `main` with a package selected by a moving runner tag, so unreleased changes can break a published installation.

## What Changes

- Provide version-controlled POSIX shell entry points at `https://m2t.run/install.sh` and `https://m2t.run/update.sh`. Updates remain explicit and external to the CLI. Document commands that surface download failures.
- **BREAKING**: Select the latest approved stable GitHub Release by default, independently of the runner's `latest` alias. Both scripts accept `--version` for one exact published version, including an explicitly selected prerelease. Releases without the new package are unsupported.
- Deliver the host CLI and global OpenCode/Codex skill in one verified GitHub Releases asset. Pull **both** public GHCR images by digest and check the runner revision and paired OpenSearch recipe before activation. This moves the first OpenSearch download to installation.
- Preserve global paths, serialized atomic activation, previous versions, recovery and runtime overrides. Separate safe English distribution errors from Magento dependency diagnostics.
- Prepare a reviewed package with the MIT license for M2T's own code and applicable third-party notices. Bind the exact package to the existing authorized release proof and document the separate anonymous consumer check required before announcing availability.

## Capabilities

### New Capabilities

- `global-distribution`: Anonymous release selection, package and image verification, safe per-user activation, release preparation and public availability evidence. This path exists only in the outstanding #31 change, with no main spec yet. The public contract replaces its private acquisition assumptions and preserves its installation guarantees.

### Modified Capabilities

- `agent-test-guidance`: Update global skill delivery, agent recovery instructions and fresh-session evidence for the anonymous distribution channel.

## Impact

- Affects `scripts/install.sh`, `scripts/update.sh`, `scripts/install.py`, release packaging and proof helpers, `runner-image.yml`, runner pull diagnostics, installer and CLI tests, README, installation guides and distributed skill. Retains existing Linux, Python 3, Docker and Compose prerequisites.
- Preserves `composer-vendor-credentials`, `execution-output-policy` and `sandbox-search-runtime`, including the read-only release consumer's actual Magento search test. Automated simulation can verify preparation while public access is unavailable.
- Excludes `m2t update`, automatic updates, independent signatures, older release packaging, Magento access changes, DNS and website hosting. This change grants no authority to publish images or releases, change visibility, deploy, or modify the separate Wiki repository.
