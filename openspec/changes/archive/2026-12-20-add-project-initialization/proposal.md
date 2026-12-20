# Proposal

## Why

Agents currently need consumer-specific filenames, an explicit GraphQL adapter and a checkout with Magento under `src/`. A versioned project configuration lets agents initialize a disposable test environment once and reuse it across worktrees and CI without embedding a private project's conventions in m2t.

## What Changes

- Add noninteractive `m2t init [--json]` with Magento root discovery, explicit root and PHPUnit source selectors, safe repeat execution and per-suite configuration diagnostics. Generate `.m2t/config.json`, a test-only environment template and named m2t derivatives alongside the Magento distribution files. Preserve originals and existing customizations.
- **BREAKING** Require initialized projects for `unit`, `test` (including grouped runs and resume) and `graphql`. Resolve test paths from the configured Magento root, default `src/`, supporting `.` and nested installations. Remove implicit consumer XML precedence.
- **BREAKING** Retire the GraphQL adapter option and environment selector without aliases. Use project configuration, a project-relative `db/dump.sql` default, one fixed synthetic key generated per template, and `http://m2t.test:8080/` on the private sandbox network. Never create a dump or import development credentials.
- Keep runtime credentials and effective configurations private. Track the selected inputs for warm reuse, scope isolation and run evidence. Migrate agent instructions, distribution, test fixtures, benchmark and release checks together.

## Capabilities

### New Capabilities

- `project-initialization`: Agent initialization, versioned settings, suite templates, discovery, integration selection and admission of configured test projects.

### Modified Capabilities

- `agent-test-guidance`: Teach authorized initialization, structured recovery and migration.
- `magento-unit-execution`: Select unit tests and configuration from the initialized Magento root.
- `grouped-test-execution`: Resolve manifest paths and integration configuration consistently with direct runs.
- `graphql-functional-execution`: Select GraphQL through project settings and reject legacy selectors.
- `graphql-functional-sandbox`: Prepare from project test inputs and bind the private endpoint and reusable state to those inputs.
- `worktree-snapshot-boundaries`: Apply runtime exclusions at the selected root and preserve versioned inputs.
- `test-run-observability`: Announce the actual configured selection without consumer-specific defaults.
- `test-run-registry`: Record selection and input identity across layouts while preserving report attribution and confidentiality.

## Impact

This changes CLI discovery, installed payloads, dependency preparation, snapshot copying, runner configuration, GraphQL networking and phase validation. Existing consumers must initialize, review and version their generated inputs and update invocations before upgrading. Release proof requires an authorized, initialized clean fixture. No changes to private repositories, historical evidence, the E2E adapter interface, generic `exec` discovery, or production systems are part of this change.
