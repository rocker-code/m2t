# Proposal

## Why

Issue #31 requires one global installation and explicit curl-to-sh entry points for both installation and update. Today the skill, PATH link and published runner are updated separately, and an existing :main image is never refreshed automatically.

## What Changes

- Add POSIX-sh install/update bootstraps using existing GitHub CLI authentication for this private repository.
- Resolve one main commit, verify the downloaded installer and package Git blobs, and activate a user-scoped version only after validating the matching published runner.
- Install the CLI and only the m2t skill globally for OpenCode/Codex; preserve projects, unrelated skills and live executions.
- Keep immutable installed versions and a stable active pointer; report progress and precise recovery information.
- Keep the development checkout's local-build behavior and explicit image overrides.

## Capabilities

### New Capabilities
- `global-distribution`: Global install/update, private download, image compatibility and safe activation.

### Modified Capabilities
None.

## Impact

New scripts, installer tests, one installed-image preference in the CLI, and CI checks. Linux requires Python 3, gh, curl, Bash and the existing Docker/coreutils prerequisites. No workflow/my-ai-skills installation or consumer-project changes. README/Wiki migration is #32 and must not remove unpublished content.
