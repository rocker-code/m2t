# Daily use

Choose existing files in your initialized project. Check suite capabilities and `$HOME/.composer/auth.json` first. Examples are illustrative.

## Check one PHP file for strict types

After `m2t init`, select a regular PHP file relative to `magento_root` (up
to 2 MiB). The default suite is `PHP Coding Standard Verification`. If
renamed, supply the exact name containing the PHP `LiveCodeTest.php`:

```bash
m2t --worktree "$root" static --testsuite "PHP Coding Standard Verification" app/code/Magento/Store/Model/StoreDimensionProvider.php
```

Keep `dev/tests/static/phpunit.xml.dist`, its bootstrap, list helpers and
locked development tools (PHPUnit, PHPCS autoload and configured extensions)
available. Static shares Unit's service-free environment lock and treats
the current file as added only in fresh scratch. Competing added lists and
unverifiable exclusions stop the run. Only `Magento\Test\Php\LiveCodeTest::testStrictTypes`
runs. A pass proves one assertion on that file. It gives no verdict on other
rules. Use `--junit` with a new file outside the worktree for private XML.
Inspect bounded stderr and use `m2t logs <execution-id>` privately.
For a missing declaration (exit 1), review the named file and rerun after
correction. Reproduce the failure only in a disposable fixture by removing
`declare(strict_types=1);`, restoring the file and repeating the command.

## Check a storefront in a browser

Run `m2t init` first. Use Linux amd64 Docker with Compose v2, a reviewed
Composer lock with MFTF, Codeception and WebDriver development packages,
and a tracked GraphQL install configuration, dump and environment template.
Allow space for a private vendor copy and the pinned headless browser
(about 3.4 GB locally). Only Functional needs the browser download.

```sh
m2t --worktree "$root" functional M2tStorefrontProductTest --junit "$reports/functional.xml"
```

The supplied test searches for Joust, follows the Joust Duffle Bag link
and checks the visible SKU `24-MB01`. For another store, pass one literal
`app/code/<Vendor>/<Module>/Test/Mftf/Test/BagTest.xml` relative to the
Magento root. Match the ASCII test name to the filename. For example:

```xml
<tests xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xsi:noNamespaceSchemaLocation="urn:magento:mftf:Test/etc/testSchema.xsd">
  <test name="BagTest">
    <annotations>
      <features value="Catalog"/>
      <stories value="Search"/>
      <title value="Open a bag"/>
      <description value="Check the visible SKU"/>
      <severity value="MAJOR"/>
      <testCaseId value="Bag-1"/>
    </annotations>
    <amOnPage url="/catalogsearch/result/?q=Joust" stepKey="search"/>
    <click selector="Joust Duffle Bag" stepKey="openBag"/>
    <see userInput="24-MB01" selector=".product.attribute.sku .value" stepKey="sku"/>
  </test>
</tests>
```

Use descriptive literal annotations and three distinct step keys in this
order. Only server-rendered guest pages work: scripts and popups are disabled.
Omit credentials, absolute URLs, interpolation, hooks, helpers and overrides.
Keep the execution log and raw reports private. Export only sanitized JUnit
to a new path outside the checkout. On interruption, inspect
`m2t logs <execution-id> --tail 30`. Check the exact worktree and job before
retrying disposal. If ownership cannot be verified, preserve the resources
and private receipt for investigation. Retry the test with a fresh export path.

If automatic disposal was interrupted, use the **same** user, state directory,
installation, Docker daemon and physical worktree. Confirm the execution ID
and job ID from its private `job` record. Point `scripts` to the active
`skills/m2t-integration-tests/scripts` directory. This recovery command
rechecks the locks and ownership before stopping any remaining services:

```sh
python3 -I "$scripts/lib/lifecycle_cli.py" dispose-functional \
  --state "${XDG_STATE_HOME:-$HOME/.local/state}/m2t" --worktree "$root" \
  --scope graphql --job "$job" --execution "$execution"
```

## Run a native SOAP test

Run `m2t init` first. Track `.m2t/config.json`, `dev/tests/api-functional/phpunit_soap.xml.dist`,
the suite's `framework/bootstrap.php`, and the matching `graphql` install config,
synthetic dump and environment template. Use locked development dependencies and
a runner with PHP SOAP enabled. Review test code and use a store without existing
integration credentials. M2T enables bearer access only in the disposable tenant.

```sh
m2t --worktree "$root" soap dev/tests/api-functional/testsuite/Magento/Customer/Api/GroupRepositoryTest.php --filter testCreateGroupSoap --resource Magento_Customer::group --junit "$reports/groups-soap.xml"
```

Select a Magento-relative `*Test.php` in `dev/tests/api-functional/testsuite/`
or `app/code/<Vendor>/<Module>/Test/Api/`. Exclusions, GraphQL, the suite wrapper,
links and globs are invalid. A literal filter includes datasets. Use one required
leaf permission or omit `--resource` for no protected access. This example checks
the saved group's ID, code and tax class through the native SOAP adapter.

Use a fresh report file outside the worktree. Check the bounded stderr summary:
exit 64 indicates invalid or empty selection, 78 configuration or evidence failure,
69 service failure and 74 export failure. Native failures take precedence. Check
the service and permission for WSDL failures, the sandbox endpoint for transport
errors and the named test for assertions. Keep `m2t logs <id> --tail 30` private.
On interruption (130), verify disposal. If cleanup is incomplete, preview the
reported job on the same worktree with `down --scope graphql --sandbox-id <job> --dry-run`
and verify ownership and inactivity before confirming with `--yes`.

## Run a native REST test

Initialize with `m2t init` and use reviewed tests and synthetic data only.
Track `.m2t/config.json`, `dev/tests/api-functional/phpunit_rest.xml.dist`,
`framework/bootstrap.php` under that suite and the matching v1 `graphql`
installation configuration, dump and environment template. Keep locked development
dependencies available. REST uses its own adapter and a fresh private store.

```sh
m2t --worktree "$root" rest dev/tests/api-functional/testsuite/Magento/Customer/Api/GroupRepositoryTest.php --filter testCreateGroupDuplicateGroupRest --resource Magento_Customer::group --junit "$reports/groups.xml"
```

Select one Magento-relative `*Test.php` under `dev/tests/api-functional/testsuite/`
or `app/code/<Vendor>/<Module>/Test/Api/`. The wrapper, GraphQL subtree, suite
exclusions, links and globs are invalid. Omit `--filter` for the file; a literal
method includes its datasets. The integration defaults to no protected access.
Grant only one required leaf. This example posts a duplicate group and checks
HTTP 400 and the decoded JSON message. A matching rejection passes.

Use a new JUnit file in an existing directory outside the checkout. It contains
verified identities, counts and sanitized failures. Named datasets are numbered.
Keep the report and private `m2t logs <id> --tail 30` output local. Exit 64 means
check selection; 78 means check configuration or evidence; 69 means check
services. A native assertion returns 1. An interruption returns 130 unless an
earlier failure applies. REST disposes of the store. If cleanup fails, use the
reported exact `down --scope graphql --sandbox-id … --dry-run` on the same root;
confirm ownership and inactivity before repeating with `--yes`.

## Magento unit tests

Use `m2t unit app/code/Vendor/Module/Test/Unit/MyTest.php` or
`m2t --worktree /path/to/worktree unit --config phpunit.xml.dist
--junit /tmp/unit.xml app/code/Vendor/Module/Test/Unit --filter testMethod`.
Paths are relative to `magento_root`; the default config is
`dev/tests/unit/phpunit.xml.dist`. Use `--config` for a reviewed alternative
relative to that directory, e.g. the stock XML above if it exists.
No host PHP/Composer or integration services are needed. Unit reuses its own
service-free PHP runtime, separate from tool/application mutable workspaces.
Every invocation receives current source in writable `/app` scratch and a
read-only installed vendor. Only the short-lived source-copy helper mounts
`/src`; the persistent test process has no host source, Git, HOME, credential or
Docker-socket mount. Known runtime-secret files are excluded from `/app`,
and Composer credentials reach only the isolated builder. This still is not
a security sandbox for untrusted project code.

Image, vendor hit/build, snapshot, PHPUnit output, duration/status and cleanup
are retained in a private host log and receipt under
`$XDG_STATE_HOME/m2t/executions/<id>/`. The caller sees a bounded result.
A zero-test/skipped-only selection exits 64,
not success; actual PHPUnit failure status is preserved. A host JUnit is written
only with `--junit`, including on failure if PHPUnit produced it. Unit runs are
not in `m2t runs` v1. Normal exit or Ctrl-C discards invocation scratch but keeps
the runtime and installed dependencies. SIGKILL can leave a detached attributed
process: the next invocation reconciles only its exact token under workspace
locking. Unknown liveness blocks reuse instead of killing the container.
Use `m2t doctor`. Preserve ambiguous state and escalate to a human/operator; read-only diagnostics
do not authorize manual deletion.

The worktree and Git index are never written; however, keep the checkout stable
during the snapshot for reproducible evidence.

## Shared vendor cache

Compatible locked inputs can reuse installed dependencies across commands. See [persistent environments](https://github.com/rocker-code/m2t/wiki/Persistent-environments).

## Integration tests

Run from any directory in the initialized Git project. Test paths start at
`magento_root`, including when Magento lives in `.` or `backend/magento`.

```sh
m2t test app/code/Vendor/Module/Test/Integration                       # one module
m2t test app/code/Vendor/Module/Test/Integration --filter SomeTest      # one class or method
m2t test 'app/code/Vendor/*/Test/Integration'                           # glob, quoted
m2t test --junit /tmp/report.xml app/code/Vendor/Module/Test/Integration
m2t --worktree /path/to/other/worktree test app/code/...                # target another worktree
```

- Supported PHPUnit options go to PHPUnit unchanged, including option values such as
  `--filter X` or `--group slow`.
- `integration.phpunit` defaults to `phpunit.xml.dist`. Override it with
  `--config <file>` relative to `dev/tests/integration`. The installation
  template defaults to `etc/install-config-mysql.php.dist` under that suite.
- By default, stderr returns a bounded result or error; selection, stage details,
  PHPUnit 10+ `Test Started` / outcome events and native PHPUnit diagnostics
  (including diffs and totals) remain in the private host log, not caller output.
  `--junit`, `--timings` and exit codes retain their contracts. Tracer warnings
  also remain in that log; the suite still runs.
- Typical PHPUnit exits are 0 pass, 1 failures and 2 errors. Also check for
  [M2T codes](https://github.com/rocker-code/m2t/wiki/Exit-codes). A different runner image can require a new vendor revision.
  GraphQL rechecks application phases against the selected inputs and backing state.
- Prefer focused runs (a module directory plus `--filter`). When diagnosing a
  preparation failure, check a limited excerpt for reuse or recovery guidance.
- The first run may pull/build the image, prepare vendor and boot services.
  The caller may see a bounded stage transition, not live preparation or test
  progress. Keep the announced run ID and [wait for completion](https://github.com/rocker-code/m2t/wiki/Agents#wait-for-a-known-execution).
  Do not infer a hang, reinstall the skill or reset state merely because cold
  setup is quiet or slow. Use a limited log excerpt if needed after failure.
- Edits to the worktree are always picked up: each run tests a fresh snapshot of it.
- A whole-suite run in one process can need more than the default 4G of PHP memory. If it dies
  with `Allowed memory size ... exhausted`, rerun with `M2T_PHP_MEMORY_LIMIT=6G` (or `-1`), or
  split the run by module.

```sh
m2t test --no-wait --test-memory --timings /tmp/phases.tsv --junit /tmp/module.xml app/code/Vendor/Module/Test/Integration --group slow
m2t test --config phpunit.xml.dist app/code/Vendor/Module/Test/Integration app/code/Vendor/OtherModule/Test/Integration
```

Choose fresh host report paths. `--no-wait` returns 73 on contention. Suite settings including `TESTS_CLEANUP` can trigger reinstallation. Per-test PHP allocation deltas are diagnostic; private logs show up to five largest increases and indicate partial or unavailable measurements. Keep peak allocation separate from container memory.

## Integration batches

```sh
m2t test --manifest manifest.json
m2t batches show "$batch_id" --json
m2t test --manifest manifest.json --resume "$batch_id"
```

Use [manifest and recovery rules](https://github.com/rocker-code/m2t/blob/main/skills/m2t-integration-tests/batches.md). Resume only verified equivalent inputs. Check terminal state, exit and file coverage; a reported file can have only skips. See [GraphQL](https://github.com/rocker-code/m2t/wiki/GraphQL), [E2E](https://github.com/rocker-code/m2t/wiki/E2E) and the [unit-only consumer CI example](https://github.com/rocker-code/m2t/wiki/CI).
