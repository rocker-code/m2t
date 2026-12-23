# Proposal

## Why

Today `m2t init` can publish seven files, including four unchanged copies and a GraphQL XML that the runner processes again. Following the first-use investigation in [#74](https://github.com/rocker-code/m2t/issues/74), use Magento's own test inputs directly so agents have fewer files to review, upgrades pick up distribution changes and repeated runs can resolve known paths immediately.

## What Changes

- **BREAKING** Keep authorized, explicit `init` mandatory. On a fresh project create only `.m2t/config.json` and `.m2t/templates/env.php.template`. Stop publishing the three PHPUnit XMLs and two installation templates under `dev/tests`.
- **BREAKING** Write every suite path explicitly in version 1 settings. Default the five suite paths to Magento distribution files, including when optional settings are omitted. Record explicit init XML selections directly. Keep per-worktree customization and existing execution overrides.
- Read the selected sources from the current worktree. Apply sandbox settings only in the runner's private effective configuration. Accept Magento's GraphQL URL placeholder while enforcing the isolated endpoint before use.
- Preserve the fixed test key, consumer-supplied synthetic dump, GraphQL tracking checks, static `init --json` v1 findings, source integrity and safe reuse. Keep unit and integration independent of GraphQL fixture availability.
- Compare first use and repeated selection with the current flow on disposable fixtures. Report file counts, interventions and measured timings separately from runtime preparation.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `project-initialization`: Limit writes to two files, define native configurable defaults and select suite inputs directly.
- `magento-unit-execution`: Use Magento's unit XML by default.
- `graphql-functional-sandbox`: Accept native functional sources and verify protected settings in private effective configuration.
- `worktree-snapshot-boundaries`: Preserve selected original XML and installation sources through synchronization.
- `test-run-observability`: Identify the actual selected source in logs, including native defaults.
- `agent-test-guidance`: Teach the two-file workflow, source selection and fixture recovery.

## Impact

Update the host project resolver and CLI guidance, runner configuration checks and phase defaults, associated fixtures, benchmark expectations, public guides and distributed skill. Keep manifest/resume equivalence, evidence formats, Docker isolation and E2E behavior intact. Ship CLI and runner together. The project is pre-release; there is no migration, legacy filename lookup, automatic deletion or new dependency. This proposal plans the product change separately from the evaluation scope of #74.
