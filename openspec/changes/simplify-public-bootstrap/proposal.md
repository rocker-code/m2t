# Proposal

## Why

The current setup prompt bundles installation with Magento configuration and a test. The terminal commands are difficult to copy and Pages omits both scripts. [Issue #93](https://github.com/rocker-code/m2t/issues/93) gives users separate install and update choices and a way to check the result.

## What Changes

- Lead setup in the README and all three site languages with two copyable OpenCode/Codex prompts. Offer the two short shell commands next, with a link to the verified download procedure. Make project configuration and testing optional.
- Package the generated scripts at the domain root and prevent any truncated prefix from starting the installer. Explain how to recognize an empty pipe even if the shell reports success.
- Exercise the advertised commands in the anonymous smoke and distinguish local simulation, deployed bytes, successful installation and update, and fresh-session skill discovery. Keep the pending warning until public proof exists.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `global-distribution`: Short commands, transfer failure semantics and evidence for the public channel.
- `agent-test-guidance`: Permission, installed version diagnosis and explicit update verification.
- `project-landing-page`: Localized setup choices, clipboard behavior and Pages publication.

## Impact

Changes affect Pages packaging, generated shell entry points, the public smoke, site templates and outputs, README, guides, Wiki sources, distributed skill and related tests. The Linux amd64 prerequisites, release policy, package format, image checks and per-user activation remain unchanged. No automatic updates, visibility changes or release operations.
