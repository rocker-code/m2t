# Design

## Context

See `proposal.md` for motivation and the explicit revision of #45's earlier clean-install-equivalence decision.

Observed implementation:

- `scripts/lib/cmd_exec.sh` classifies normal Magento manifests as `fresh`; `runner/bin/m2t-exec-build` installs into a disposable vendor on every such invocation.
- `vendor.sh` already provides immutable named dependency volumes, completion markers, builder/use locks and a shared Composer download cache. Integration, unit and GraphQL use a separate three-input cache.
- `cmd_test.sh` already runs a persistent runner, synchronizes source, and locks the integration instance. Unit currently creates a disposable container.
- `compose/instance.yaml` and `compose/graphql.yaml` each define their own MariaDB with `/var/lib/mysql` on tmpfs and fixed logical database/user names.
- `m2t-graphql` has a reusable installation/baseline, but its invalidation path bundles dump import, upgrade, DI compilation and reindex. Its runner currently receives database-root credentials.
- `m2t-install-config` already generates private integration configuration outside source. GraphQL renders its own runtime and PHPUnit configuration.
- `instance.sh`/`cmd_down.sh` delete labelled per-instance Docker resources; a shared server cannot use that ownership model. Database ownership must survive even if environment containers disappear.
- Planning is on `ed0aced`. Local main `62212189` was inspected separately: SQL execution, output capture and agent guidance have since landed. They must be integrated, not replaced by this branch's older behavior. In particular, `db:sql` must resolve a logical database independently of a per-scope DB container.

This is a cross-cutting architecture change, so the schema's condition for a design document applies.

## Goals / Non-Goals

**Goals**

- Make the warm development loop cheap and predictable without treating every tool invocation as a clean Composer installation.
- Separate infrastructure lifetime, dependency revision lifetime, Magento installation lifetime and test-process lifetime.
- Share the database server, not test data or administrative authority.
- Preserve explicit source/Git grants, cold-path authentication, phase failure status, real test execution and retained evidence.

**Non-Goals**

- A general storefront stack, DDEV replacement, production database integration, automatic worktree/branch removal or a universal script read-tracing system.
- Re-auditing remote repositories on every warm command.
- Sharing every service globally. Search, AMQP, Valkey and GraphQL HTTP remain isolated per existing scope/job in this change.
- Changing test selection, weakening fixtures or empty-suite gates, replacing run/batch schemas, publishing images or updating the GitHub issue during planning.

## Decisions

### 1. Persistent environment coordinator, not a permanent command process

Use an environment coordinator in the host CLI to resolve identity, acquire locks, ensure required components, validate receipts, refresh source and launch the requested process.

```text
worktree command
      |
      v
identity + environment lock
      |
      +--> persistent PHP / dependency layer
      +--> isolated tool and unit workspaces
      +--> integration workspace + database
      +--> GraphQL workspace + database + HTTP
                         |
                         v
               shared owned MariaDB
               persistent data volume
```

A worktree has a lightweight persistent tool/unit PHP runner and its existing scope-specific application runtimes. They reuse the same dependency preparation API/revision; they do not need to share one mutable filesystem. Reuse an existing compatible runtime where its mount/authority contract fits. Idle runner count is secondary to avoiding repeated install and database-server duplication.

Commands start only required services. `exec` and `unit` do not start application services. Integration and GraphQL start their own required services and connect to the shared DB. Existing unselected `exec -- php -v` remains the runner-only fast path.

Alternative rejected: one all-purpose mutable Magento directory and database for every command. Integration bootstrap and GraphQL HTTP have incompatible cleanup assumptions.

### 2. Deterministic identity and durable ownership

Use a versioned environment record below the executor's existing private state root. Derive project identity from the canonical Git common directory, or selected Composer project root outside Git; combine it with canonical worktree path and validated job token. Store the full identity and compare it on every resource lookup.

Derive SQL-safe bounded names such as `m2t_<project8>_<worktree12>_it` and `_gql_<job8>`, with empty-token handling explicit. These are examples; collision detection checks the complete stored digest, never only the visible slug. Moving a checkout creates a new identity, leaving old state inspectable rather than silently adopting it.

Maintain ownership in private host records and a small server-side M2T administrative catalog. Record provisioning intent before creation, then atomically transition to owned/ready. Crash recovery reconciles intent, exact database/user name and full environment ID. Existing names without matching provenance are conflicts, not adopted resources.

Administrative catalog/credentials are unavailable to test accounts. Database ownership is not inferred from a name prefix or Docker listing order.

### 3. One durable MariaDB per executor installation

Create a separately labelled Compose project for shared infrastructure, keyed by executor installation/Docker context. The server uses a named volume, a verified health check and restart policy. Resolve database image to an immutable identity and store server arguments in an infrastructure compatibility record.

All compatible worktrees use this server. A conflicting DB image/configuration request fails clearly; it never recreates or upgrades the shared data volume. An explicit future server-upgrade workflow is outside this change.

Do not publish a host database port. Attach only M2T application runtimes needing SQL to the owned internal infrastructure network. A short-lived provisioning helper receives administrative credentials from private executor state; persistent runners/HTTP receive only their own database account.

Use distinct random credentials per scope/job with grants restricted to the exact database. Escape SQL identifiers and grant wildcard characters: underscores in database names must not turn grants into cross-database wildcard access. Assert effective grants before handing a database to a runtime.

Alternative rejected: one server per worktree or scope; it duplicates startup and memory. A shared account with privileges on all M2T databases is also rejected.

### 4. One installed dependency lifecycle for all commands

Introduce dependency format v2, leaving legacy caches intact. Its base identity contains:

- Composer directory and manifest/lock bytes;
- immutable runner ID, including Composer/PHP/platform configuration;
- the fixed effective Composer install options and dependency-format version;
- content, file inventory and safe resolved targets of local path packages;
- automatically recognized local install inputs, including generated-autoload inventory where relevant.

Package paths must resolve inside the sanitized project and contain no dangling or escaping links. Compute identity from the copied snapshot; recheck source inputs before publication and before a live writable execution. Normal business PHP outside those inputs is not part of the vendor key.

Known core inputs can be tracked; arbitrary scripts/plugins cannot be inferred universally. For manifests with opaque local effects, bind the installed revision to its environment and reuse it there until tracked inputs change or the caller explicitly requests `reset --scope vendor`. Document that custom local install-input changes require that reset. Do not claim equivalence to a fresh install or silently share opaque outputs between worktrees.

For recognized inputs and equivalent local packages, immutable revisions can be shared across worktrees and across command types. Plugins alone are not a reason for a fresh install on every invocation. The Magento audit plugin runs as part of real dependency preparation, not as a prerequisite for every warm execution.

Build into a new immutable revision/generation under the existing builder lock. Publish only after successful install, link materialization, post-build input recheck and completion receipt. Keep a use lock for every consuming runtime; never overwrite a volume under an active command. Explicit vendor reset increments the environment's refresh generation so even an otherwise identical key cannot pick the invalidated revision.

Keep the existing fixed Composer credential source and its cold/warm validation contract. Credential values reach only ephemeral builders, never persistent runners, vendor volumes or logs. Reuse the download cache strictly as a download optimization, not a compatibility certificate.

Alternative rejected: remote metadata revalidation adapters for each Composer plugin. The approved contract is installed-environment reuse, not a simulated new install for every command.

### 5. Phase receipts and targeted invalidation

Keep one private versioned receipt per phase/scope, with input digest, dependency revision, backing-state identity and successful completion. Atomically publish only after validation. Persist receipts with their environment; transient connection files can be regenerated without repeating installation.

| Phase | Relevant changes | Required response |
| --- | --- | --- |
| Dependencies | Manifest, lock, runner, effective options, local package/tracked install inputs or explicit vendor reset | Select/build immutable revision |
| Initial DB baseline | Missing database, selected dump/template change or explicit reset | Prepare only that scope's baseline/installation |
| Module setup | Module list/config import, `module.xml`, declarative schema/whitelist, setup scripts and schema/data patch inventory/content | Invalidate application readiness and apply supported config import/upgrade |
| DI/generated code | DI XML, dependency revision, enabled modules, class/constructor signature inventory | Invalidate affected generated state; regenerate/compile only when required |
| Indexes | Indexer/search configuration or invalid Magento index state | Reindex affected indexes when possible |
| Ordinary source | Business method bodies and tests outside other tracked inputs | Refresh code only |

Compute a stable PHP class/constructor signature inventory using the runner's parser/tokenizer, excluding method bodies, so ordinary logic edits do not force DI compilation. Parse failures are explicit preparation errors, not an excuse to reuse unknown generated code.

Integration still lets Magento's test bootstrap control its test sandbox. Its required schema/setup inputs invalidate only that sandbox when safe in-place upgrade is unsupported. GraphQL upgrades its own installation and recaptures a verified baseline after required application changes. Editing an already-applied data patch is not guaranteed to rerun it through `setup:upgrade`; detect that case and give a scope-specific reset instruction.

Do not run setup commands before arbitrary `exec` argv. An exec tool can run with valid dependencies while application setup remains pending. If the caller explicitly invokes `bin/magento setup:upgrade`, that is their requested command, not automatic preparation.

Restart validates the database identity, installation state and phase receipts; it does not invalidate them solely because a container ID changed. Missing tables, failed preparation or inconsistent state invalidates only affected phases.

GraphQL fixture/HTTP hygiene remains separate: DIRTY state can require baseline restore and associated search/index recovery even with unchanged installation inputs. Such recovery is logged as hygiene, not misrepresented as a new installation.

### 6. Current code, persistent storage, per-invocation authority

Retain sanitized read-only host source and refresh owned workspaces before execution under their locks. Keep tool/unit scratch separate from application snapshots and discard scratch mutations between commands. Persistent storage must not make yesterday's isolated PHPCBF edit visible in today's test.

A default tool process can use the persistent runner. For `--write`, `--git` or interactive authority combinations that require different mounts, launch an invocation-scoped helper against the same prepared dependency/environment layer; do not recreate dependencies. Never widen a persistent runner's mounts and leave them available to later unprivileged invocations.

Preserve caller UID/GID, literal argv, stdin, alternate Git index mapping, exit codes, coverage preflight and current bounded-output/private-log behavior. Stop attributed command processes on interruption, not the entire persistent runner. An unverifiable detached process prevents reuse until reconciled.

Stop/quiesce the selected HTTP runtime before replacing its snapshot and resume it only after successful source/preparation validation. Different worktrees and independent jobs remain runnable in parallel.

### 7. Generated configuration stays outside versioned source

Keep selected project XML/templates authoritative. Render effective PHPUnit XML and `install-config-mysql.php` into private environment state mounted at stable container paths, and generate Magento `env.php` only in the owned snapshot. Do not write generated XML or credentials into the checkout or require `.gitignore` edits.

Preserve selected suites, filters, custom bootstrap and relative paths by resolving from the original configuration directory, then use the generated effective config internally. Unit configs remain service-free. Regenerate on template/identity changes or after loss of transient files, without treating configuration regeneration alone as a database reinstall.

Alternative rejected: overwrite `phpunit.xml.dist` or a consumer's existing ignored configuration. Externally stored generated files meet the non-versioned requirement without weakening source-integrity guarantees.

### 8. Locks distinguish shared infrastructure from mutable environments

Acquire a worktree admission lock before enumerating/starting work; destructive worktree-wide cleanup takes it exclusively. Scope/job execution locks cover source synchronization, application preparation, commands and baseline hygiene. The tool/unit layer has its own workspace lock. Grouped integration execution retains its lock across all groups.

Use short-lived infrastructure/catalog locks only for shared service provisioning and database ownership mutations, not the whole test. Dependency publication uses the existing key-level build/use locks. Define one order: worktree admission, sorted scope/workspace locks, dependency locks, then short-lived infrastructure/catalog lock. Shared-service startup can happen under the latter without acquiring another worktree lock.

`down` acquires admission and every selected scope nonblockingly; any active or unverifiable process returns busy before deletion. Normal execution retains wait/`--no-wait` policy. No global test lock serializes independent databases.

### 9. Down removes the environment, never the checkout

Proposed interface:

```text
m2t --worktree <path> down --dry-run
m2t --worktree <path> down --yes
m2t --worktree <path> down --scope integration --yes
m2t --worktree <path> down --scope graphql --sandbox-id <token> --yes
m2t --worktree <path> reset --scope vendor
```

Unscoped down includes tool/unit and all owned integration/GraphQL job identities for that worktree. Explicit scope retains narrow cleanup; `--sandbox-id` still requires GraphQL. Interactive deletion displays the same plan and asks for confirmation. Noninteractive calls require `--yes`; it is consent, never a bypass of ownership/activity checks.

Dry-run performs discovery and validation only, with no service startup or database provisioning. Revalidate under locks before real deletion. Record deletion intent, remove exact owned databases/accounts and exclusive runtime resources, then finalize ownership records. Retain pending deletions on partial failure so later retry can finish safely. If MariaDB is stopped, return an actionable failure rather than silently forgetting its databases.

Retain shared MariaDB/server volume/network, referenced dependency revisions, Composer downloads and existing historical evidence. Do not call `git worktree remove` or delete source. Reset stays scoped to test state; vendor reset is a dependency refresh operation, not a database reset.

GC uses exact ownership and locks for orphaned database cleanup; absence of containers is not enough to discard persistent database ownership. It never garbage-collects the shared service/volume automatically. Missing or inconsistent provenance is reported and preserved.

### 10. Diagnostics and current-main SQL compatibility

Status/doctor distinguish shared infrastructure health from environment preparation, pending upgrades, DIRTY functional state and pending deletion. Report a stopped service as stopped, not automatically corrupt. Count shared database volume storage once, not once per worktree.

After integrating current main, route `db:sql` through the exact owned logical database/account while verifying the shared infrastructure identity. Its no-start/no-provision contract, XML stdout, secret-safe diagnostics, exclusive scope lock and GraphQL READY invalidation remain unchanged. Update its now-outdated per-scope-container/name spec scenarios as part of that integration, before implementation is declared ready.

The bounded SQL clarification approved in https://github.com/rocker-code/m2t/issues/45#issuecomment-7167431878 separates administrative admission verification from caller SQL. Only fixed trusted read-only metadata queries may use the existing isolated ephemeral administrative helper to verify infrastructure/catalog provenance, full environment/database/account identity, authentication/effective grants and quiescence. No caller SQL enters that helper or selects its queries. Caller SQL uses exclusively the existing scoped account, never root or an administrative fallback; no grants are broadened for catalog, `mysql` or another environment.

Keep helper credentials/client configuration, catalog contents and ownership secrets private to the control plane, unavailable to the scoped client, persistent runtimes, stdout/stderr and logs. A read-only helper filesystem alone is not a SQL privilege boundary. Verification cannot start services, provision, repair, reconcile, change grants or mutate database/catalog/ownership state. Missing/conflicting provenance, pending operations, unverifiable quiescence or any verification failure refuses caller SQL without repair or fallback.

Retain worktree admission and the selected scope/job's exclusive lock continuously across verification, execution and accounting. Preserve literal argument/stdin transport, XML result ordering, native client status and secret-safe failures, partial DML/DDL effects and GraphQL READY invalidation before caller SQL, including failure/interruption. This exception does not authorize administrative caller SQL or change diagnostics/lifecycle contracts.

Candidate building blocks are the read-only `shared_database.existing`, strict `database_operation.owner(..., allow_empty=False)` and `assert_idle` checks plus the existing ephemeral admin transport. These are investigation-grounded reuse candidates, not implementation approval: `Admin.query` accepts SQL internally, so the future adapter must confine it to fixed trusted verification queries and must not call provisioning, journal reconciliation or mutation paths. A new scoped catalog view/procedure/grant is rejected as unnecessary authority/lifecycle expansion; literal scoped-only catalog verification is impossible with the deliberately private catalog. Task 6.5's focused CLI/live proofs must establish the separation before acceptance.

## Risks / Trade-offs

- **Shared server failure affects several environments** -> Keep independent databases, health checks, exact version compatibility, durable volume and fail-closed ownership; do not mistake shared infrastructure for production-grade backup.
- **Persistent state can retain test pollution** -> Keep integration fixture rules and GraphQL baseline verification/restore; persistence is not proof of cleanliness.
- **Unknown custom install inputs can become stale** -> Document installed-state semantics and explicit vendor refresh; isolate opaque outputs by environment rather than promise universal automatic detection.
- **Generic SQL grants can widen access accidentally** -> Generate separate users, escape wildcard identifiers, inspect effective grants and test cross-database denial.
- **Stop-by-container cleanup can kill unrelated work** -> Attribute and stop only the invocation process; require liveness reconciliation before reuse.
- **Phase decomposition can omit invalidation edges** -> Table-driven fixtures for every phase/input class, negative warm-run assertions and real Magento cold/warm evidence.
- **Persistent volumes grow** -> Report per-database/environment usage and provide confirmed targeted down/GC; never silently reclaim live or ambiguously owned state.
- **Scope is larger than the original #45** -> Mark breaking contracts and use independently testable tasks; no claim of compatibility with the old external-audit acceptance criterion.

## Migration Plan

1. Integrate the latest target main into the implementation checkout, preserving SQL, bounded output, agent guidance and unrelated OpenSpec changes. Revalidate these deltas against that exact base; reconcile SQL spec wording before coding its routing change.
2. Introduce versioned environment/catalog/dependency formats alongside legacy resources. Legacy entries remain readable and are labelled as legacy in status.
3. Fresh v2 environments use shared durable MariaDB. Do not silently import or destroy existing tmpfs databases, which may contain active or dirty test state.
4. If a selected worktree still owns a legacy test environment, fail with a previewable explicit reset/down migration instruction. After confirmed cleanup of its legacy resources, prepare its v2 environment normally. No production/development data migration is required.
5. Update CLI help, documentation, hooks/CI cleanup examples and agent guidance for persistent lifecycle, `down --dry-run`/`--yes`, dependency reset and the installed-state contract.
6. Validate a candidate image with controlled cold/warm loops, targeted changes, container recreation/reboot-equivalent stop/start and two-worktree isolation. Actual host reboot is a separate operator-controlled check, not performed by tests without authorization.
7. Rollback: stop new commands, retain all v2 shared data/catalog resources and use explicitly selected legacy-compatible runtime resources. Never start an older MariaDB against the v2 volume or reinterpret its databases as legacy disposable state. Recreate disposable test state only after explicit scoped consent.

## Open Questions

No unresolved product decision blocks this proposal. Exact helper filenames and receipt serialization can follow existing shell/Python patterns without changing the contracts above. Automatic arbitrary script/plugin read tracking, global consolidation of search/queues/cache and in-place shared-server version upgrades remain out of scope.
