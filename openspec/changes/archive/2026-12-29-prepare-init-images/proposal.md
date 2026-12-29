# Proposal

## Why

The catalog installer leaves Docker untouched. Issue #141 makes `m2t init` the point where a project can obtain its exact images and discover download or verification problems before running tests.

## What Changes

- **BREAKING**: successful init now requires supported exact Magento metadata and access to Docker. Keep existing options, v1 configuration and file preservation.
- Prepare the selected runner and only applicable services. Verify local identities, acquire misses and reuse verified progress offline or after interruption.
- Report image counts separately from static suite inputs and test outcomes. Document the additive JSON contract for #122 and reusable selection boundary for #121.

## Capabilities

### New Capabilities

### Modified Capabilities

- `project-initialization`: prepare verified images before file publication and extend machine and human results.

## Impact

Changes project initialization, shared image helpers, source candidate builds, packaged resources, CLI help, agent guidance, usage examples and fixture assumptions. Preserves installer behavior and existing execution defaults. Suite execution, CI matrix orchestration and release publication remain outside #141.
