# Proposal

## Why

Global setup pulls a fixed runner and search pair before it knows which runtime a project needs. With #138 and #139 delivered, #140 can verify the complete release locally and defer Docker access until use.

## What Changes

- Install, reinstall and update catalog packages without Docker or a project. Preserve public commands, pins, completion evidence and atomic migration.
- Validate every required profile and reference before activation. Verify actual managed images on demand, retaining PHP 8.4 for standalone tools.
- Separate anonymous pull evidence from installation evidence and document historical packages that still pull eagerly.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `global-distribution`: change when image verification happens and how installed consumers prove readiness.

## Impact

Bootstrap source and generated scripts, packaged installer and runtime readers, installer and release tests, public smoke and English guidance. Keep the historic CI example pinned. Project selection in init (#141), sandbox routing, publication and pruning are outside this change.
