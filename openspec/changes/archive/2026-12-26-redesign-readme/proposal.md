# Proposal

## Why

The project page invites developers to delegate a Magento task, but its setup prompt sends agents to a README that opens with two long shell scripts and leads with an integration test. Readers need a recognizable path from the page to a first unit test, with a direct shortcut for returning users.

## What Changes

- Reorganize the root README around the eleven topics in `docs/M2T-OpenPencil/M2T/reference/index.html`, in page order. Give the opening a direct link to Getting started.
- Use English for the review draft to match the page. Reuse its visual identity, explain worktree isolation through a concrete example and offer prompts readers can copy.
- Show installation and explicit update in separate, independently copyable blocks with exactly one command line each. Retain the pending public validation warning and the existing safeguards before execution.
- Show how to initialize a project with permission, check the selected suite and run one existing unit test. Link out to installation, configuration, daily use and recovery details.
- Adapt documentation checks to the new presentation while retaining coverage of both documented transfer paths and existing agent guidance.

## Capabilities

### New Capabilities

None. This documentation change uses `skip_specs: true`.

### Modified Capabilities

None. The current initialization, agent guidance, PHP access and public distribution requirements continue to apply. The two external entry points, transfer checks and release selection stay the same.

## Impact

The implementation touches `README.md`, selected documentation assets and README checks in `tests/installer/`. Preserve the detailed Portuguese guides and their existing commands. Verify asset availability in a clean checkout before relying on local design files.

No changes to the CLI, installer, agent skill, website, deployment or release process. No public installation claim, live validation, Wiki publication or second README translation is included.
