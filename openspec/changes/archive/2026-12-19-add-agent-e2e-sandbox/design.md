# Design

## Context

At `2d42ff14a530ca3644bd3beaa52e3ba69ea7f2d5`, `cmd_graphql.sh` requires consumer PHPUnit files, probes from the runner, stops HTTP and runs hygiene. `m2t-graphql-phases.sh` restores when live data differs from the clean baseline. That would erase intentional E2E changes. `compose/graphql.yaml` also mounts the whole read-only checkout and listens on all container interfaces, including the shared MariaDB network. See [proposal.md](proposal.md) for the new boundary.

## Goals / Non-Goals

**Goals:** Reuse V2 ownership, immutable dependencies, verified Minimum search, application checks and baseline primitives. Keep endpoint availability, action success and consumer test results distinct.

**Non-Goals:** No new test registry, background test scheduler, public SQL scope, alternate search distribution, external tunnels, automatic handling of real customer data or changes to GraphQL hygiene. Assume reviewed consumer code and synthetic inputs on a trusted local host. Loopback does not authenticate other users of that host.

## Decisions

### 1. A public command with one result owner

Dispatch `e2e` through `scripts/m2t` and `lib/cli.sh`. Capture the action result at the outer boundary before fallible worktree, argument and dependency checks. Use the existing private capture conventions and keep diagnostics on stderr. Explicit `--json` selects a single versioned data object on stdout, including catchable errors. Without it, give a concise stderr result including the ready URLs. Never evaluate JSON as shell, interpolate raw adapter errors, forward arbitrary argv or accept interactive stdin.

All actions require the existing 1–128 character sandbox token grammar, without defaults or ambient selection. Use one explicit root or the nearest compatible Magento `src/` project; E2E checks the manifest, lock and Magento entry points independently of `worktree.sh`'s integration-suite requirement. Preserve exact lifecycle resolution even if adapter inputs disappear. Reject missing, duplicated or irrelevant selectors.

| Action (plus `--sandbox-id ID`, optional `--json`) | Successful outcome |
| --- | --- |
| `up --adapter NAME [--timeout SECONDS]` | Verified `ready`, including compatible reuse |
| `status` | One observation of `stopped`, `preparing` or `ready`; failed/unverifiable state returns nonzero |
| `seed --scenario NAME` | `ready` with scenario changes |
| `reset` | `ready` at the installed baseline |
| `down --dry-run` / `down --yes` | Bounded owned target preview / confirmed `stopped`; require exactly one to preserve teardown consent |

Example: `{"version":1,"action":"up","sandbox_id":"suite-a","adapter":"demo","state":"ready","result":"ok","base_url":"http://127.0.0.1:18080/","graphql_url":"http://127.0.0.1:18080/graphql","exit_code":0,"error_code":null,"guidance":null}`. The port is illustrative. Return `result:error` independently of state: a rejected scenario can leave verified `ready` intact. Use `failed` with null URLs when verification is impossible; do not overwrite healthy durable state on a rejected call. Map stable reasons to `common.sh` exits: `usage` 64, `worktree` 65, `timeout`/`readiness`/`seed_failed` 69, `vendor` 70, `busy` 73, `platform` 76, `adapter`/`unknown_scenario`/`incompatible`/`ownership`/`recovery_required` 78. Preserve signal status and the first failure through finalization. Give bounded, selection-specific guidance including when to preserve and escalate.

### 2. Explicit adapter data and isolated execution

Use a reviewed Git project with `.m2t/e2e/<name>/adapter.json`. V1 names and scenario keys match `[a-z][a-z0-9_-]{0,63}`. Example:

```json
{"version":1,"install":{"mode":"fresh"},"config":{"locale":"en_US","currency":"USD","timezone":"UTC"},"scenarios":{"catalog":"scenarios/catalog.php"}}
```

`fresh` uses Magento's native noninteractive installation. `dump` instead declares `dump` and `template` as project-relative paths to a committed synthetic SQL dump and test env template, followed by applicable config import/upgrade. Use reviewed test-only key material compatible with that dump, never production keys. For the dump example use `docker/db/dump.sql` and `src/app/etc/env.php.template` and extract applicable validation from `runner/bin/m2t-graphql`. Keep project-specific data in adapters. Validate config keys and values against supported locale, currency and timezone; the runner owns connectivity, test credentials, generated environment, storage, index prefix and both web base URLs. Validate effective store overrides and reject unsafe endpoints. No adapter command strings, Compose overrides or host hooks.

Reject duplicate/unknown fields, unsupported versions, ambient paths, traversal, links through any component, nonregular files, runtime secret paths and undeclared scenario entry points before mutation. Limit dump/template to reviewed tracked test inputs, not arbitrary configuration files. Scenario paths are relative to the adapter directory under `scenarios/`. Verify the bytes used match the selected revision before execution, including the copied files. Only a trusted, non-root sandbox PHP process invokes the fixed selected script with the Magento snapshot as working directory, its normal bootstrap and restricted database credentials. Exit zero denotes completion subject to application and endpoint checks. No command is built from the scenario name.

Use a short-lived copy step with an explicit source allowlist (reviewed tracked `src/` content, selected adapter and declared test files), preserving `m2t-snapshot-lib.sh` exclusions before reads, including stale runtime copies. Exclude secrets, Git metadata, host vendor, generated state and unrelated files. Keep the raw checkout out of application, scenario and serving containers. Check source fingerprints across copying; refuse drift. Reuse V2 vendor preparation with the same protected input boundary. `up` retains the normal fixed-HOME credential prerequisite even warm; only an ephemeral cold dependency builder receives Composer auth or dependency download access. No secrets in runtime mounts, manifests, logs or result data. Other E2E actions use the bound installation without vendor preparation.

### 3. V2 identity and lifecycle

Extend `environment.py` identity and stored-record validation with scope `e2e` and required job ID, separate database suffix and unchanged existing digests. Propagate job through `vendor.sh`, database provision/removal, runtime checks, diagnostics and search ownership. Use worktree admission then selected environment lock, followed by dependency/infrastructure locks in existing order. Revalidate full records, daemon, immutable IDs, labels, expected mounts, networks, peers, account grants and live operations before effects. Extend internal idle checks without enabling `db:sql --scope e2e`. The existing integration runtime check assumes `/src`; validate E2E's narrower mounts separately.

Keep an atomic private operation record inside the owned environment, including generation, adapter/input digest, installed baseline reference, service identities, port and pending action. The host coordinator alone publishes state. While a proven operation owns the lock, `status` can read a consistent preparing record without queuing behind installation. Outside a transition verify the record, actual backing and endpoint under non-mutating admission; recheck generation before returning. Never create a missing record on discovery. A lost writer with an unfinished operation is failed, not indefinitely preparing. No setup or repair from status.

`environment_lifecycle.py` and `lifecycle_gc.py` must recognize every E2E role and network, keep its digest in ownership discovery and regard a serving endpoint as active even between requests. Preserve existing generic idle-worktree rules. Unscoped teardown refuses an active worktree before deleting anything. Only explicit E2E retirement may close its live ingress after validating the full target. Reuse scoped removal plans, quiescence, revalidation and pending database deletion records; retire the listener, containers, exclusive network/storage, DB and account. Verify port release by the selected publisher, never kill a process newly using that port. Retain incomplete cleanup for exact retry, including partial cold preparation. If worktree identity is lost, preserve ambiguous resources and escalate for ownership reconciliation.

### 4. Loopback ingress and deadline

Use a separate E2E Compose topology. Keep Magento, scenario runner, dedicated Minimum, Valkey and AMQP on internal networks; only database clients also join the owned internal DB network. Bind Magento HTTP only to its private application interface. Keep the shared DB interface free of HTTP listeners. A minimal M2T-controlled relay with a fixed upstream on that private network owns the sole Docker-assigned `127.0.0.1` TCP mapping on a dedicated publication network. It has no DB network, application mounts, credentials, consumer code, forwarding of arbitrary destinations or IP routing. No application component joins the publication network. This avoids relying on port forwarding from an internal-only bridge or giving Magento outbound connectivity.

Require a local Linux amd64 daemon with verified loopback isolation (Docker Engine 28+ for the [older L2 exposure](https://docs.docker.com/engine/network/port-publishing/)); fail closed on unsafe or ambiguous publication. Validate actual binding, peer identity and fixed target before using the allocated port. Retain the publisher across compatible operations, with upstream closed during mutations. Configure Magento for that origin before baseline capture. Use a bounded host POST for `storeConfig { store_code }` with proxies and redirects disabled, bounded body, HTTP 200, valid JSON, nonempty requested data and no `errors`. Internal TCP health alone cannot establish readiness.

Give `up` a monotonic budget from entry (default 900 seconds; `--timeout` accepts integers 1–3600). Cover lock waits, helpers, pulls/builds, services, installation and probe retries. Supervise blocking children and container-side work; bound termination and diagnostics, revoke publication authority on expiry and stop only attributed work. An expired or interrupted operation leaves no usable readiness proof; preserve ambiguous survivors for verified recovery. Do not rely on killing the Docker client to stop in-container writes. Fail competing mutations promptly with 73 where waiting is unsafe.

### 5. Baseline and transitions

- **Cold up:** record intent before writes. Validate snapshot, owned DB, schema, generated state, effective index modes and materialization. Reuse the phase, index and SQL/search attestation primitives with E2E-specific inputs, omitting PHPUnit configuration. Capture installed SQL, mutable file baseline and search proof together, outside the writable reach of scenario/HTTP processes. Bind to environment, source, adapter including scenarios, runtime, vendor, configuration and index policy. Commit readiness only after host verification.
- **Compatible up:** verify live services, installation, baseline integrity, inputs and endpoint. Keep the active generation, port, sessions and mutations. Comparing live rows to pristine SQL or invoking GraphQL hygiene here would destroy intentional changes. Reject incompatible inputs without replacement; suggest a new ID or authorized scoped recreation.
- **Seed/reset:** validate selection and scenario or baseline first. Record pending state, close access and verify HTTP, outstanding writers and previous operations quiescent before writes. Run the scenario once, verify affected indexes and refresh applicable caches. On reset restore the installed SQL and file snapshot, clear exclusive transient state including queues, sessions and caches, rebuild dedicated search/index data and verify consistency. Never promote current mutated data to the baseline. Reopen and probe before publishing ready. A failed/interrupted mutation blocks serving and reuse until verified reset or confirmed retirement. Missing or corrupt baseline requires explicit recreation.

## Risks / Trade-offs

- Consumer code is trusted test code; schema validation cannot sanitize a production dump. Require reviewed synthetic fixtures and test-only templates, and reject unsafe effective configuration.
- A relay and persistent HTTP extend the ownership checks beyond `compose/graphql.yaml`. Prove actual isolation and interrupted cleanup with Docker and separate clients; static template tests alone are insufficient.
- The project contains no Magento application. Use opt-in disposable consumer copies assembled before invocation with example adapters in their tracked inputs. Verify both the pinned fixture and an independent compatible Magento project. Keep missing prerequisites visible in the evidence matrix.

## Migration Plan

Ship the CLI, skill and matching runner together. Reject incompatible images before changing a selection. Existing scopes and receipts require no migration. Before downgrading to a CLI that cannot read E2E records, retire only authorized E2E IDs with the matching version and verify `stopped`; retain the compatible CLI for unresolved ownership or pending cleanup.
