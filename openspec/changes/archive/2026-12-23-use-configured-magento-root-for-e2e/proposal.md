# Proposal

## Why

`m2t e2e` still looks for Magento in `src/` even when the checkout selects another installation. [Issue #76](https://github.com/rocker-code/m2t/issues/76) lets an agent serve the intended application without moving files or risking another installation's data.

## What Changes

- Use one E2E project per Git worktree. Read `magento_root` from its top-level `.m2t/config.json` and support `.`, `src` and safe subdirectories such as `shop/web`. Keep `src` when the file or field is absent. E2E requires neither `init` nor PHPUnit or functional GraphQL fixtures.
- **BREAKING** for checkouts that relied on E2E ignoring their configuration: an explicit selection takes precedence over `src/`. Invalid settings or a missing selected installation fail with exit 78 and no fallback.
- Use the selected application for required files, Composer, the isolated copy and reuse checks. Keep the v1 adapter, its scenarios and declared installation inputs anchored to the project. Exclude local runtime files, credentials, other checkouts and sibling Magento installations even when Magento is at `.`.
- Preserve compatible data and ports. Reject a different root for an existing ID without replacing its data. Keep preview and confirmed removal available to the verified owner after configuration changes.
- Update the agent skill and E2E guide with selection, errors, recovery and examples of the existing CLI and JSON v1 handoff.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `e2e-sandbox`: Select and isolate one Magento root, bind reuse to that root and preserve scoped teardown across configuration changes.
- `agent-test-guidance`: Explain supported layouts, adapter paths and safe recovery when the selected application changes.

## Impact

The host E2E coordinator and input selection use the existing project and dependency helpers. The change covers CLI, runner and live acceptance tests, `skills/m2t-integration-tests/SKILL.md` and `docs/wiki/E2E.md`. The public commands, JSON v1 fields, adapter format, loopback probe and worktree/ID ownership stay stable.

Managing several projects within one Git checkout is out of scope. Other test commands retain their existing project discovery. This change adds no client execution, application edits, business scenarios, Maestro integration or shared E2E/GraphQL adapter.
