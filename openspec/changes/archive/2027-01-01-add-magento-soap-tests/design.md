# Design

## Context

See [proposal](proposal.md) and [#126](https://github.com/rocker-code/m2t/issues/126). At `4b3f67ced889809b47ee37841c1bc9fc8ee44a3d`, REST already has disposable functional execution and fifteen checks run across five suites. Its JSON probe and signed access checks cannot establish SOAP execution.

### Frozen producer contract

[Fixture #1](https://github.com/rocker-code/m2t-magento-fixture/issues/1) was delivered by [PR #3](https://github.com/rocker-code/m2t-magento-fixture/pull/3). Freeze [0216215efa40e9216d97b117c570850beca24b7b](https://github.com/rocker-code/m2t-magento-fixture/tree/0216215efa40e9216d97b117c570850beca24b7b), the same tree as the verified PR head. The producer supplies matching public stores. M2T owns test selection, authorization, runtime and execution evidence. Source and lock checks establish the following binding; live acceptance remains pending.

| Store | Patch / profile | Runner / PHPUnit / laminas-soap | Native SOAP XML |
| --- | --- | --- | --- |
| `magento-2.4.7` | 2.4.7-p10 / m247 | php83 / 9.6.15 / 2.13.0 | listener and extension |
| `magento-2.4.8` | 2.4.8-p5 / m248 | php84 / 10.5.45 / 2.14.0 | extension bootstraps and subscribers |
| `magento-2.4.9` | 2.4.9 / m249 | php85 / 12.5.14 / 2.15.0 | extension bootstraps and subscribers |

Pair each `magento_root` with `db/<store>/dump.sql` and `.m2t/templates/<store>/env.php.template`. Under `dev/tests/api-functional/` all three use `phpunit_soap.xml.dist`, `./framework/bootstrap.php`, `config/install-config-mysql.php.dist`, `TESTS_WEB_API_ADAPTER=soap` and `soap.wsdl_cache_enabled=0`. The WSDL pattern, ext-soap requirement and case below are common. `tests/live/matrix_cell.py` owns the expected rows, detached checkout, allowed v1 selection edit and checksum checks. Verify them before and after execution. Never write to the reference fixture.

## Goals / Non-Goals

**Goals:** Share the safety checks that apply to both disposable API commands. Keep the native test, service, response and assertions authoritative. Support reviewed project tests beyond the example.

**Non-Goals:** No general SOAP client, arbitrary PHPUnit passthrough, permanent store, new project schema, new image variant, alternate adapter, edition-specific flow or change to release authorization.

## Decisions

### 1. Mirror the REST command surface

```text
m2t [--worktree <root>] soap <test-path> [--filter <method>] [--resource <acl-id>] [--junit <new-host-file>]
m2t soap --help
```

Use a closed `rest` or `soap` choice from `cli.sh` dispatch. Reuse parsing in `cmd_graphql.sh` and bounded input checks in `project.py`. Preserve the existing v1 discovery and `graphql` installation, dump and template fields; select the appropriate API XML directly for the invocation. Reject endpoint, request, adapter, credential, job and runtime overrides. Clear inherited execution, timing, registry and cleanup state before help, setup or traps.

Require tracked configuration, bootstrap and seed inputs. Accept current contents of one regular Magento-relative `*Test.php` in `dev/tests/api-functional/testsuite/` or `app/code/<Vendor>/<Module>/Test/Api/`. Honor effective exclusions. Explicitly reject `testsuite/Magento/WebApiTest.php` and the GraphQL subtree: the SOAP XML comments out the GraphQL exclusion. Reject links, globs, escapes and ambiguous layouts. Preserve spaces and case. Use a literal method identifier with the existing anchored dataset-aware filter and verify actual names. A positional PHPUnit path by itself can bypass suite exclusions.

### 2. One disposable lifecycle with suite-specific identities

Extend `m2t_functional_execute`, `m2t-sync`, `m2t-graphql` and `m2t-effective-phpunit.php` at their REST branches. Share selection, synchronization, runtime verification, process completion, report validation and disposal. Keep the REST XML and INI allowlist, country JSON probe, signed denial, owner files, receipt format, `dispose-rest` recovery and R1/R2 evidence intact. GraphQL retains its own probe, persistent state, hygiene and run registry. Duplicating a runner would leave multiple implementations of lock, interrupt and recovery handling.

Use `compose/graphql.yaml` internally with a fresh `soap-<32 hex>` job and distinct private `soap-…` execution. Reject existing state under lock. Bind worktree, suite, execution, job, environment generation, expected images, mounts and database ownership before allocation. Keep `/src` and vendor read-only, tenant credentials scoped and writable snapshot, generated files, index, queue, cache and reports isolated. Verify source and suite digests including current XML, install config, bootstrap and test at sync; check installed packages and observed runtime before use. Reuse only verified compatible immutable inputs and owned infrastructure.

Register cleanup early. Collect private evidence before losing runner scratch. Keep shared admission and exclusive job locks through exact disposal in `lock.sh`, `lifecycle_cli.py` and `environment_lifecycle.py`. Verify matching prefixes **and** private ownership, database provenance, service identities and quiescence before removal; revalidate after stopping. Reject mixed REST/SOAP bindings. Preserve partial state on uncertainty. Bound retries, support `--cleanup` after cancellation and give exact same-worktree `down --scope graphql --sandbox-id <job> --dry-run` guidance before confirmed recovery. Never tear down a peer or shared cache.

### 3. Authorize before loading the selected WSDL

Check ext-soap and required client/server support in the selected runtime. Preserve native listeners and extensions. Accept only the disabled SOAP cache directive in addition to the safe timezone setting; reject duplicates, unsafe XML and conflicting settings. Force private installation settings, blank source credentials, disabled debugging and the fixed `http://m2t.test:8080/` base. Verify effective constants and database in the native PHPUnit process. Use bounded service readiness first. A protected schema can only be checked **after** authorization: `Webapi/Model/AbstractSchemaGenerator.php` filters metadata by grants and caches results.

Share `m2t-rest.php`'s guarded OAuth helper initialization, empty parentless role, exact leaf grant and effective permission verification. Refuse helper replacement, additional identities and all-access fallback. `Webapi/Model/Authorization/SoapUserContext.php` checks integration bearer authorization on all pins. The test module's configuration does not establish the restored store's settings. Before allowing bearer use, prove the disposable tenant has no other usable integration credentials. If necessary, enable `oauth/consumer/enable_integration_as_bearer` only inside that tenant, refresh its configuration and schema caches and verify the effective setting for HTTP. Refuse uncertain state. Prove denial of unrelated protected SOAP access with the same identity and distinguish denial from unavailable transport. No secret in argv, diagnostics or exported data.

### 4. Protect the actual native exchange

`WebapiAbstract::_webApiCall` allows explicit adapter choice and `Webapi/Adapter/Soap.php` accepts a custom token. Enforce SOAP dispatch and reject alternate identities at this boundary. Prefer a narrow runner-local guard around native adapter/client creation in the private bootstrap, retaining native service discovery, argument conversion, serialization and response handling. Check the expected adapter shape and refuse unsupported paths. Keep the project and vendor files untouched.

For each selected service, use the installed store code from the native adapter. Strictly validate the generated origin, path and service query before credentials leave the process. Fetch the WSDL with the scoped identity, finite size/time limits, no proxy or redirects. Reject faults, DTDs, entities, imports, external schema references, malformed or ambiguous bindings and mismatched SOAP 1.2 addresses. Require the requested operation on the bound port. Pass the validated bytes via a private local document to the native client with caching off. Checking a probe and letting the client refetch an unchecked URL leaves a second destination uncontrolled.

Constrain actual operation transport to that validated address with bounded, redirect-free requests. Preserve native SOAP response and fault handling. Bind a small private observation of the WSDL digest, service, operation and response outcome to the current job and native execution. Exclude readiness and denial controls. Require an actual exchange for success; a swallowed transport error cannot pass. Treat an unexpected SOAP fault as execution failure unless the native test demonstrably checks an expected fault. Never record bearer values or envelopes in this observation.

After candidate `m2t --worktree <root> init --json`, run:

```text
m2t --worktree <root> soap dev/tests/api-functional/testsuite/Magento/Customer/Api/GroupRepositoryTest.php --filter testCreateGroupSoap --resource Magento_Customer::group --junit <new-host-file>
```

On all pins `GroupRepositoryTest.php:580–610` selects SOAP only. `Customer/etc/webapi.xml:47–51` maps save to the group leaf (`etc/acl.xml:21`). Fetch `/soap/<store-code>?wsdl=1&services=customerGroupRepositoryV1`. `Webapi/Model/Soap/Server.php` generates the operation address `/soap/<store-code>?services=customerGroupRepositoryV1` with the native admin-to-`all` mapping where applicable. Verify `customerGroupRepositoryV1Save` with null input ID, code `Create Group SOAP` and integer tax class 3. The test asserts a non-null returned ID, reloads that row and compares ID, code and tax class. Expect one case and four assertions. The generated ID is local to this disposable tenant. No fixed ID, date or locale dependency.

### 5. Preserve diagnostic and evidence boundaries

Use job-bound phase/reason markers for WSDL, authorization and transport errors. Read only allowlisted values and reject stale or inconsistent markers. A missing report or numeric exit cannot diagnose the failing phase. `project.py` must reconcile bootstrap and completion, native status, fresh bounded single-owner JUnit, exact file/class/method/datasets, positive assertions and enclosing totals. Keep `soap.json`, native report and log private. Bind input and report digests, runtime, adapter, permission, exchange and selection to the execution and verify the final result and disposal separately. Rebuild sanitized JUnit, number named datasets and publish atomically without overwrite outside the checkout. Preserve `m2t.run` v1. `logs.py` selects associated private executions offline.

Keep stdout empty for execution. `output_capture.sh` and `m2t_cli_exit` report bounded English stderr with known stage, ID, exit, proven counts, available duration and log availability. Preserve the first failure through capture, export and cleanup.

| Outcome | Example, abbreviated | Exit |
| --- | --- | --- |
| S1 | `M2T: passed \| 1 executed, 4 assertions` | 0 only after finalization |
| S3 | `No matching tests ran. Check the selected soap target.` | 64 after zero; invalid selection also 64 |
| Setup | `SOAP extension unavailable. Check the selected runner.` | 78; preserve vendor 70 and platform 76 |
| S2 | `SOAP WSDL unavailable. Check the sandbox service and permission.` | Native nonzero, or 69 for service failure before PHPUnit |
| Transport | `SOAP transport failed. Check the sandbox endpoint.` | Native nonzero or service 69 |
| Assertion | `SOAP assertion failed: testCreateGroupSoap.` | Native 1 with matching proof |
| Invalid proof | `SOAP execution failed. Check the private log.` | Native nonzero or 78 after zero |
| Finalization | `SOAP JUnit export failed. Use a fresh file outside the worktree.` | 74 for export; 130 for catchable interruption absent earlier failure |

### 6. Extend the current matrix after live proof

Use `tests/live/native-suites.py` with the literal method and grant. For S2 in a separate local detached copy, change only the selected method's service reference to a valid but nonexistent service so the adapter requests a broken local WSDL. Guard the pin, original bytes and allowed config edit; verify the intended WSDL failure through the real CLI, restore exactly the controlled edit even on catchable interruption, compare Git state and retry cleanly. Preserve unexpected edits. Never expose a public injection flag or allow a control to supply passing evidence.

After S1 on all three pins, extend `matrix_cell.py`, `matrix_gate.py`, `image_catalog.py` and `runner-image.yml` with `soap` / `SOAP` and 1/4. Verify both reports, private observation, receipt, status, cleanup and observed patch, PHP, Composer, PHPUnit, runner, DB, search, AMQP and cache against the original selection and candidate catalog. Preserve one build per variant, only selected transfers, trusted triggers, read-only jobs, independent retries, cap nine, `fail-fast: false`, always-run cleanup and latest-attempt checks. Keep `failed` for verified assertions and `error` with zero counts for setup or unverifiable execution. Publish only existing v1 fields bound to revision, fixture, build, job, run, attempt, UTC time and source.

Use `scripts/site/results.py` and `matrix_report.py` with the shared registry and `matrix_soap` in all 16 catalogs. Preserve the authoritative main snapshot, expiry, seven-day boundary, accessible table, RTL layout and independent prior results. Keep installed release verification separate.

## Risks / Trade-offs

- **Privilege or address drift** → Reject unverifiable grants, stale schemas, unguarded requests and redirects. Run reviewed code with synthetic data only. Arbitrary PHP remains outside the trust boundary.
- **Cross-suite regression** → Preserve REST behavior with existing tests and real REST evidence. Exercise mixed job disposal and GraphQL reuse. Keep previous package inventories valid.
- **Additional work** → Measure cold and warm dependencies, setup, execution, teardown, contention, resource use and summary size. Retain disposable stores despite repeated imports; bound retries and avoid extra variants.

## Migration Plan

Record the CLI decision in #126 before implementation. Prove the command and controls before enabling checks and reporting. Roll back the SOAP command, runner, matrix and reporting changes together if necessary, retaining the fifteen existing checks, release protections, private evidence and scoped recovery for outstanding jobs.
