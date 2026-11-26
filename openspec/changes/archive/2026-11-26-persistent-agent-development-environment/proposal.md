# Proposal

## Why

Agents repeatedly invoke Composer tools and Magento tests during development, but `exec` rebuilds disposable dependencies for normal Magento manifests and each test scope duplicates a database server. M2T should provide a lean, persistent development environment: prepare once, execute against current code, and update only the state whose inputs changed.

## What Changes

- Introduce persistent, lazily prepared environments identified by project, worktree and optional job token. Reuse PHP and prepared dependencies across `exec`, `unit`, integration and GraphQL without merging their mutable test state.
- **BREAKING** Replace `exec`'s repeated clean-install equivalence contract with installed-environment semantics. An unchanged prepared vendor does not require rerunning Composer plugins or external repository audits. Composer runs when preparing or refreshing dependencies, not on every tool invocation.
- Identify dependency revisions using manifest, lock, immutable runner identity, Composer directory and relevant local package inputs. Ordinary application edits update source without reinstalling dependencies.
- **BREAKING** Replace per-scope tmpfs database servers with one M2T-managed MariaDB service per local executor installation and compatible server configuration, backed by a persistent volume. Separate databases and restricted users by project/worktree/scope/job; preserve data across container stops and reboot.
- Keep integration and GraphQL databases separate inside that server. Start application services only for commands needing them; preserve GraphQL baseline hygiene.
- Track successful preparation phases independently. Run install, `setup:upgrade`, DI preparation, imports and indexing only when their affected inputs or backing state require it.
- Generate private, non-versioned PHPUnit/install/runtime configurations from selected project templates without overwriting consumer files.
- **BREAKING** Make unscoped `down` remove all M2T environment resources and databases for the selected worktree, with preview and explicit confirmation. Preserve scoped cleanup, shared infrastructure, shared dependencies, historical evidence, and the Git worktree itself.
- Update lifecycle diagnostics, documentation, agent guidance and cold/warm validation evidence.

## Capabilities

### New Capabilities

- `persistent-development-environments`: environment identity, lazy persistent preparation, shared durable database ownership, generated configuration and targeted invalidation.

### Modified Capabilities

- `container-php-execution`: persistent installed dependencies and environment reuse with unchanged explicit source/Git authority.
- `magento-unit-execution`: persistent PHP/dependency reuse with a separate current-code unit workspace and no application-service startup.
- `graphql-functional-sandbox`: logical database isolation on shared MariaDB and durable restart validation.
- `test-job-lifecycle`: worktree-wide versus scoped teardown, confirmation, dry-run, activity protection and shared-resource preservation.
- `worktree-snapshot-boundaries`: versioned dependency identity rather than the frozen legacy three-input key.
- `sandbox-sql-execution`: select the owned logical database and restricted account on shared infrastructure rather than a per-scope database container.

## Impact

- Related to #45, but deliberately broader than its original cache optimization; the owner's current planning decisions supersede the earlier requirement to revalidate external plugin metadata before every hit. This proposal does not update the GitHub issue.
- Affects `scripts/lib/{worktree,instance,vendor,lock,cmd_exec,cmd_unit,cmd_test,cmd_graphql,cmd_down,cmd_reset,cmd_gc,cmd_status,cmd_doctor}.sh`, Compose definitions, runner provisioning/configuration/synchronization and GraphQL preparation, CLI/runner/live tests, README/Wiki/help/skill and CI lifecycle examples.
- The planning checkout is at `ed0aced`; inspected local `main` at `62212189` also includes `db:sql`, newer bounded-output contracts and agent guidance. Implementation must integrate those changes and retarget SQL ownership checks to the shared service without losing current behavior.
- No host PHP/Composer, host vendor, production database access, full storefront tooling, worktree deletion, release, deployment or implementation is introduced by this planning action.
