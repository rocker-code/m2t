# Design

## Context

Inspected main 41f4feecf9892c13095242e480445e727a852674, image.sh, CLI entry point, runner-image workflow and Bats harness. Existing capabilities do not cover distribution. GitHub connector has repo write access; shell gh is unauthenticated and Docker is unavailable in this executor. Wiki is enabled but browser is signed out, and git access to the Wiki requires credentials; #32 publication is currently blocked independently of implementation.

## Goals / Non-Goals

Global per-user install/update through curl plus sh. No consumer mutations, Docker installation, credential collection, automatic updates, or replacement of my-ai-skills. Preserve local development builds.

## Decisions

1. Private bootstrap URL uses GitHub contents API with raw Accept header and curl auth sourced from existing gh login (no literal token in docs). Inside install.sh/update.sh a complete shell function is parsed before invoking any action, making a truncated function fail before running mutations. Download installer metadata to a private temporary directory using gh, verify decoded content against the Git blob SHA with Python, then execute. Both scripts resolve main and share installer.py; update is a separate entry point, not m2t update.
2. Use Python 3 stdlib for the installer, file validation, JSON and atomic filesystem operations; avoid new package dependencies and unsafe archive extraction. Fetch the Git tree for the resolved commit and copy only skills/m2t-integration-tests resources by verified blob content. Reject links/unsafe paths, missing mandatory resources and API truncation. Keep sources from runner/ out of installed packages so automatic development builds cannot activate accidentally.
3. Use existing workflow sha-<7> image tags, verify org.opencontainers.image.revision equals full package commit, and inspect RepoDigests for an immutable ghcr.io/rocker-code/m2t-runner digest. Always pull on install/update. Generated installed image metadata supplies the default digest to image.sh; explicit M2T_RUNNER_IMAGE still takes precedence. A rebuild of a tag must not mutate prior installed versions. No changes to runner publication are needed except adding installer CI checks.
4. Store versions below XDG_DATA_HOME/m2t, serialize with flock/fcntl, and switch active using an atomic symlink replacement. Stable CLI and agent symlinks reference active; detect and reject unmanaged destinations before any activation. Old versions are retained. Reuse a version only after validating its manifest and bytes; otherwise preserve conflicts. Roll back newly created global links if setup fails. Do not update shell startup files; show export PATH when necessary.
5. Skill global paths are XDG_CONFIG_HOME/opencode/skills/m2t-integration-tests and HOME/.codex/skills/m2t-integration-tests. The CLI path is HOME/.local/bin/m2t. Environment controls retained at runtime, with default runner explicitly pulled even when the current process has an image override; no persistence of that override. The updater prints that override remains runtime-owned.
6. Existing legacy installations are diagnosed; do not auto-delete or overwrite unknown copies. Explain manual removal of the specific prior managed link after inspection. No recursive cleanup.

## Risks / Trade-offs

- Initial login is required because the repository/package are private. Bootstrap authentication is not anonymous; do not expose the repository.
- GitHub App connector does not provide shell credentials; genuine authenticated install, Docker smoke, and agent discovery cannot be claimed from stubs. CI and user-machine evidence remain separate gates.
- curl-to-sh cannot detect an empty input's upstream failure without caller pipefail; retain the requested command and document this exact limitation.
- Git blob hashes ensure consistency with the HTTPS GitHub API, not independent authenticity.
- Retaining immutable versions uses disk; automatic pruning is deliberately excluded to avoid breaking active processes.

## Evidence Matrix

| Obligation | Implementation | Proof |
| --- | --- | --- |
| sh/dash and complete bootstrap | scripts/install.sh, update.sh | real shell subprocess with stub gh, truncated/error responses |
| Global files and no local build | installer payload selection, global links | isolated HOME/XDG installer tests, installed --help |
| Existing image refreshed, identity verified | Docker pull/inspect, installed digest | stub calls and mismatched/missing-label failures; published-image smoke pending |
| Concurrency/rollback/conflicts | installation lock and active symlink | subprocess/concurrency and failure injection tests |
| Live versions/overrides | immutable version roots and image.sh | installed resource preservation and CLI override tests |
| Agent discovery | global skill paths | filesystem tests; new OpenCode/Codex session verification pending |

## Migration Plan

Publish changes through a reviewed PR; URLs become usable after merge. Publication of the same commit's runner must finish before installing it. Leave old installations intact on conflict and show precise migration guidance. Rollback preserves previous immutable directory; restoring its active symlink is documented rather than deleting versions.
