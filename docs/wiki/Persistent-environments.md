# Persistent environments

The [0.1.0 changelog](https://github.com/rocker-code/m2t/blob/main/CHANGELOG.md#010--2026-11-26) records persistent environments from #45. This page describes the reviewed checkout. Verify the installed CLI and paired runner; GitHub Latest `v0.2.2` lacked the assets required by today's installer at review. See [installation](https://github.com/rocker-code/m2t/wiki/Installation).

## Identity

```sh
m2t --worktree /path/to/feature test app/code/Vendor/Module/Test/Integration
m2t --worktree /path/to/feature unit app/code/Vendor/Module/Test/Unit
m2t --worktree /path/to/project exec --composer-dir packages/tool -- php -v
m2t --worktree /path/to/feature graphql --sandbox-id job-1 app/code/Vendor/Module/Test/ApiFunctional/GraphQl
```

Use existing paths. V2 combines canonical project (Git common directory or non-Git Composer root), canonical worktree, scope (`tool`, `unit`, `integration`, `graphql`) and optional GraphQL job. Linked worktrees share project identity but have distinct workspaces, generated settings and databases. Select different tokens for parallel jobs and the same token for reuse. Moving a checkout changes identity; matching basenames cannot adopt earlier state.

`${XDG_STATE_HOME:-$HOME/.local/state}/m2t/environments-v2/<name>/ownership.json` records full digest and identity despite shortened names. Directories are 0700 and files 0600. Missing, contradictory or linked records require investigation. Never edit private records to force reuse.

## Resource lifetime

Tool and unit PHP runtimes start lazily with separate workspaces. Each invocation refreshes writable source scratch and discards edits. Catchable interrupts stop attributed work while preserving the runtime. `--write`, `--git` and interactive helpers grant access for one invocation. Application workspaces refresh under lock independently. Compatible immutable vendor revisions and download caches can outlive individual environments. Execution logs and receipts survive ordinary teardown.

The shared MariaDB service belongs to the executor installation and identified daemon. Its immutable image, recorded arguments, named volume, internal network, health check and `unless-stopped` policy are separate from application jobs. A stopped container or recreation with the same volume need not lose data. Normal preparation can resume the service. Incompatible requests preserve it; server upgrades require separate planning.

Provisioning records durable intent before creation and checks complete host and server catalog evidence on retry. Preserve conflicts, missing catalogs and lost administrator credentials. Never recreate proof from names or a lone marker. Only temporary helpers have administration. Persistent applications receive restricted credentials with grants for one exact database. GraphQL baseline restoration after mutation is separate from installation and never grants access to neighboring jobs.

## Preparation and invalidation

| Change | Expected work |
| --- | --- |
| Manifest, lock, runner, recognized local inputs or vendor reset | Prepare a compatible installed revision and recheck application compatibility. |
| Changed dump/template or missing installation | Rebuild selected baseline as required. |
| Modules, settings, schema, whitelists, setup scripts or patches | GraphQL import/upgrade; reset only the authorized integration selection when safe upgrade is unavailable. |
| DI XML, signatures or missing generated files | Regenerate DI through GraphQL compilation or integration bootstrap as needed. |
| Indexer/mview changes or invalid index | Repair affected indexes. |
| Method body or test alone | Refresh code without forcing reinstall, import, upgrade, compilation or full reindex. |
| Dirty HTTP or fixture state | Restore the verified baseline independently of installation receipts. |
| Restart with valid backing and receipts | Reuse valid phases and regenerate transient settings. |

Selected XML and templates control bootstrap, suites, filters and supported options. Effective settings live in private `/m2t/etc` with relative paths resolved in the original suite context. Application `env.php` stays inside the snapshot. For opaque plugin/script input changes use authorized `reset --scope vendor`. This advances dependency generation without database reset or setup upgrade just for a tool. Reuse provides no fresh remote audit.

## Diagnosis and locking

`status` and `doctor` observe legacy state, infrastructure binding, operations, pending deletion, dirty state and receipts without starting services or issuing administrative SQL. Shared health and storage count once. Integration phases include `integration` and `di`; GraphQL includes `setup`, `di`, `index` and `application`. `database_host_state=ready` indicates credential/ownership preparation only. `recorded-unverified`, `server_catalog=not-queried` and `upgrade_readiness=validate-current-source-and-database-on-next-command` leave actual schema, index and hygiene verification to the next normal command.

Acquire worktree admission before ordered scope/workspace locks, dependencies and short infrastructure/catalog locks. Independent workspaces may run concurrently. Worktree teardown requires exclusive admission and all selected locks without waiting. A conflict releases acquired locks before removal. A free lock or stopped container alone cannot prove process death. Preserve uncertain liveness and pending deletion. Teardown never starts a stopped shared database just to finish deletion. Restore availability and retry the same selection.

Container stop/start and recreation checks do not establish host reboot behavior. Only an operator may schedule a reboot trial on an idle disposable fixture. Record immutable image, identity, receipts and positive results first. Afterwards repeat the same selection and verify ownership, code, persisted database and reuse logs. Preserve failed proof for diagnosis.

## Migration and rollback

Follow [scoped previews and confirmation](https://github.com/rocker-code/m2t/wiki/Common-workflows). Preserve evidence and authorize disposal only of idle legacy selections. Never adopt old tmpfs databases or caches as v2. Next use prepares new state without importing development data or removing Git files, index, branch or registration. Preserve nonprivate legacy lock directories for operator review; GC cannot silently adopt them.

For rollback stop new invocations and preserve v2 infrastructure and catalog. Never start older MariaDB against its volume. Use explicitly selected resources compatible with the older runner. Recreating test state requires separate scoped approval.
