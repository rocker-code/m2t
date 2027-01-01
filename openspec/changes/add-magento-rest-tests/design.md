# Design

## Context

See the [proposal](proposal.md) and [CLI decision in #125](https://github.com/rocker-code/m2t/issues/125). At `ff74e6393a4ae333e53d4f657714f807b08d9b81` the functional runner already handles private HTTP, seeded installation, service readiness and isolation. Its GraphQL probe, options and result handling cannot prove a REST test. The matrix verifies twelve jobs.

The hard producer dependency is [fixture #1, delivered by #3](https://github.com/rocker-code/m2t-magento-fixture/pull/3). Freeze `0216215efa40e9216d97b117c570850beca24b7b` as in `tests/live/matrix_cell.py`. These are source and lock findings. Live proofs remain pending.

| Store | Magento / profile | Runner / locked PHPUnit | REST extension layout |
| --- | --- | --- | --- |
| `magento-2.4.7` | 2.4.7-p10 / m247 | php83 / 9.6.15 | extension and listener configuration |
| `magento-2.4.8` | 2.4.8-p5 / m248 | php84 / 10.5.45 | extension bootstraps and subscribers |
| `magento-2.4.9` | 2.4.9 / m249 | php85 / 12.5.14 | extension bootstraps and subscribers |

All three use `dev/tests/api-functional/phpunit_rest.xml.dist`, `./framework/bootstrap.php`, `config/install-config-mysql.php.dist` and `TESTS_WEB_API_ADAPTER=rest`. Relative to the fixture root, pair each store with `db/<store>/dump.sql` and `.m2t/templates/<store>/env.php.template`. The method, route, permission and expected response below are identical across pins. The product version comes from the selected project.

## Goals / Non-Goals

**Goals:** Share the existing installation and teardown mechanisms while keeping REST state disposable, the selected test authoritative and the CLI usable for project-specific tests.

**Non-Goals:** No v1 configuration migration, general request client, arbitrary PHPUnit passthrough, persistent REST store, multi-role permission editor, other adapter, edition dependency or new release workflow.

## Decisions

### 1. Select one native file from the initialized project

```text
m2t [--worktree <root>] rest <test-path> [--filter <method>] [--resource <acl-id>] [--junit <new-host-file>]
m2t rest --help
```

Use `cli.sh` for dispatch and project-free help. Keep REST parsing separate from GraphQL's passthrough. Use `project.py` for bounded data-only validation and existing root resolution. Select REST XML directly for this invocation and reuse only `graphql.install_config`, `graphql.dump` and `graphql.env_template`. Preserve `SUITES`, the selection fields read by `worktree.sh`, init capabilities, E2E and GraphQL configuration. Require tracked configuration and seed inputs, including REST XML and bootstrap; allow current test edits. Recheck source, config, bootstrap and selected file identity in `m2t-sync` before testing.

Honor the native real suite's `testsuite` and `../../../app/code/*/*/Test/Api` roots, `testsuite/Magento/GraphQl` exclusion and any further effective exclusions. Reject `testsuite/Magento/WebApiTest.php` (the wrapper), unsupported layouts, unsafe links, escapes, globs, duplicate options and option-like paths. A positional PHPUnit path alone can bypass suite exclusions. Preserve spaces, case and literal argv. Convert a supplied method to an escaped exact match allowing native dataset suffixes only. Verify the observed method and file even when PHPUnit matches case-insensitively. Never substitute the compatibility case for a caller's selection.

### 2. Share functional preparation and isolate ownership

Factor the common phases of `cmd_graphql.sh` and `runner/bin/m2t-graphql` around explicit suite choices. Keep the existing functional infrastructure (`compose/graphql.yaml`, `environment.py`, database ownership and search checks) behind a fresh, internally generated, high-entropy job token for each REST execution. Bind the token to the private REST execution and worktree before provisioning. Refuse collisions or pre-existing state under lock; never select the GraphQL default or accept a caller token. Keep the public command, evidence and stages distinct. A second persistent scope would duplicate lifecycle and recovery code.

Reuse verified images and immutable vendor inputs, scoped database credentials, generated settings, import, index integrity and lock checks. Isolate writable snapshot, tenant, search, queue, cache, reports and HTTP service; mount source read-only and keep execution unprivileged. Verify `m2t-verify-suite` observations before PHPUnit. Preserve GraphQL reuse and hygiene; REST disposes of the mutated store even after a pass. Avoid restoring a baseline just to destroy it.

Register cleanup before the first allocation. On every exit, stop owned processes, quiesce HTTP, collect private evidence before losing runner scratch, and dispose of the exact functional selection. Coordinate release of execution locks with the existing nonblocking `cmd_down.sh` admission and revalidation to avoid self-deadlock. Use the recorded token and verified ownership for bounded preview and confirmed teardown, including an idempotent CI `--cleanup` retry after cancellation. Never infer ownership from a prefix or remove shared services, caches or peers. Preserve incomplete receipts and give scoped recovery instructions if evidence or liveness is uncertain.

### 3. Bind the active adapter and permission in the test process

Extend `m2t-effective-phpunit.php` with REST-specific checks. Require a unique REST adapter and native bootstrap, retain generation-specific extensions, and enforce private installation settings, disabled installation, cleanup and `http://m2t.test:8080/` throughout. Reject malformed XML, DTDs, duplicate or conflicting settings; eliminate source service credentials from effective use. Keep documentation generation off. Use the private networks with no host publication or external fallback. Probe a fixed anonymous REST resource such as `/rest/default/V1/directory/countries/US` on the fixture with bounded time, no redirects, HTTP 200 and decoded `id=US`. Keep readiness independent of the test verdict and avoid requiring a specific country in other projects.

In `framework/Magento/TestFramework/TestCase/Webapi/Adapter/Rest.php`, the default call requests credentials with a null resource list. `Authentication/OauthHelper.php` can grant all resources on that path. Use a small private bootstrap wrapper that loads the original bootstrap once, verifies runtime constants and seeds the helper's credential cache **in the same PHPUnit process** with an explicit empty list or the one reviewed leaf from `--resource`. Validate against the installed ACL and inspect effective grants before requests. Refuse unsupported helper behavior, broader grants or replacement of the scoped identity; never retry with default privileges. Prove denial of an unrelated protected operation. Keep tokens and authorization headers out of argv, summaries and exports. Only execute reviewed project code; the sandbox does not authorize running arbitrary untrusted PHP.

### 4. Prove a real response and preserve failure evidence

After candidate `m2t --worktree <root> init --json`, use this selection:

```text
m2t --worktree <root> rest dev/tests/api-functional/testsuite/Magento/Customer/Api/GroupRepositoryTest.php --filter testCreateGroupDuplicateGroupRest --resource Magento_Customer::group --junit <new-host-file>
```

`Magento\Customer\Api\GroupRepositoryTest` lines 237–275 enforce REST and create a known group. `createGroup()` at 1073–1089 asserts persistence four times; removing the registry entry leaves the database row. The test submits the duplicate via `POST /rest/<store-code>/V1/customerGroups` with the same code, null ID and tax class 3. `Customer/etc/webapi.xml` requires `Magento_Customer::group`. The native `HttpClient/CurlClient.php` throws with the response body and observed HTTP code. The method directly decodes JSON, checks the string `message` equals `Customer Group already exists.` and checks 400. Expect one case and six assertions. This proves the response in one native request; a successful probe or plain-text exception cannot supply it.

For R2 change only the expected message inside that method in a detached disposable copy. A second occurrence belongs to another method. Check the original pin, bytes and allowed config diff first. Require the exact failing assertion, native 1 and failed REST cell. Restore only the known edit in `finally`, including on catchable interruption, compare bytes and Git state and rerun clean. Preserve unexpected changes for diagnosis. Keep this control local and outside passing artifacts.

Use `output_capture.sh`, `logs.py` and `m2t_cli_exit` for a private `rest-…` execution receipt. This keeps `m2t.run` v1 unchanged. Associate current input digests, runtime, active adapter, permission, selection, process status, cleanup and report digest with the execution. Reuse safe JUnit export from `project.py` with a new destination outside the worktree, no symlink traversal or overwrite, private permissions and atomic publication. Avoid GraphQL's existing destination removal. Retain raw diagnostics privately; redact sensitive content from exported failure details and publish only verified fields.

Validate fresh bounded JUnit leaves, owning file, class, method, distinct datasets, counts, assertion outcomes and enclosing totals against the completed process. Reject missing, unsafe, stale, empty, skipped-only, partial, duplicate and conflicting evidence. Preserve the original nonzero exit through export, cleanup and log finalization. A numeric exit alone cannot classify an assertion. Keep stdout empty and bound English stderr to the selection, ID, known phase, status, proven counts, available duration and log availability.

| Outcome | Example, abbreviated | Exit |
| --- | --- | --- |
| Verified | `M2T: passed \| 1 executed, 6 assertions` | 0 after finalization |
| Empty | `No matching tests ran. Check the selected rest target.` | 64 after zero |
| Setup | `Restore dev/tests/api-functional/phpunit_rest.xml.dist.` | 78; retain service 69, vendor 70 and platform 76 |
| Execution | `REST execution failed. Check the private log.` | Native nonzero such as 2, or 78 for invalid proof after zero |
| R2 | `REST assertion failed: testCreateGroupDuplicateGroupRest.` | Native 1 |
| Interrupted | `REST execution interrupted.` | 130 absent earlier failure |

### 5. Extend the single matrix and report

Use `tests/live/native-suites.py` with the literal method for REST, bypassing its regex construction only for this command. Verify actual private JUnit and receipt against the pinned selection, before/after fixture, report digest and runtime in `matrix_cell.py`. Use the functional image roles (runner, DB, search, AMQP, cache) in `image_catalog.py` and `matrix_gate.py`. Reconcile all IDs with the candidate catalog and exact versions with `ROWS`. Bind the private execution to job, run and attempt. No override, extra variant, new public fields or personal credentials.

Add `rest` / `REST` with verified 1/6 to the shared registry and one axis entry to `runner-image.yml` only after real three-patch proof. Keep the single producer, trusted triggers, read-only permissions, `fail-fast: false`, parallel cap of nine, independent retries, bounded cleanup and existing replay protections. Use `failed` only for verified assertions, `error` with zero counts for setup or invalid execution, and withhold success if cleanup fails. Preserve the independent installed release proof. `scripts/site/results.py` already iterates the registry. Add `matrix_rest` to all 16 catalogs and preserve the trusted main snapshot, stale boundary, accessible headers and RTL rendering.

## Risks / Trade-offs

- **Privilege or adapter drift** → Verify the native helper cache, ACL denial, private URL and adapter on each generation. Block on incompatible behavior. No all-access fallback.
- **Fresh store cost** → Measure cold and warm dependency paths, setup, test and teardown, output size and service footprint. Keep mutable state disposable despite extra imports. Record incremental job time and contention.
- **False success or leakage** → Compare process and private evidence, exercise the JSON negative and synthetic secrets, and retain only allowlisted public summaries.
- **Distribution drift** → Prefer existing packaged host files and runner image contents. If inventory changes, update `scripts/distribution.py` and generated installer/update scripts together while preserving exact historical inventories, modes and validation.

## Migration Plan

The issue decision precedes wiring. Validate the CLI and live controls first, then enable the checks and localized reports together. Require hosted proof on the delivered candidate. Roll back the command, runner changes, added jobs and reporting together if necessary, preserving prior package support, evidence, twelve existing checks and release protections.
