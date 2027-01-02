# Magento profile selection

[`compatibility.json`](scripts/lib/compatibility.json) schema 2, revision 2 selects
one profile per `base`. Each base accepts the plain release and every `-pN`
security patch (positive decimal N without leading zeros). `fixture` identifies
the exact version exercised. Selection alone gives no test result for other patches.
M2T 0.4.3 uses revision 1 and accepts only the three fixture versions.
Increment `revision` for policy changes and `schema` for incompatible format changes.
Keep image digests in release metadata.

| Profile | Coverage | Restored fixture | Root and lock PHP minors | Restore PHP | Project PHPUnit |
| --- | --- | --- | --- | --- | --- |
| m247 | 2.4.7 and 2.4.7-pN | [2.4.7-p10](https://github.com/magento/magento2/blob/72561bf80652f57cc642a03e2c9a51d74a285b14/composer.json) | 8.1–8.3 | 8.3.36 | 9.6.15 |
| m248 | 2.4.8 and 2.4.8-pN | [2.4.8-p5](https://github.com/magento/magento2/blob/870a22c63d9d9b68fa3297962e2d5d5841115814/composer.json) | 8.2–8.4 | 8.4.27 | 10.5.45 |
| m249 | 2.4.9 and 2.4.9-pN | [2.4.9](https://github.com/magento/magento2/blob/755e34dd689021c5165db9d35ecff74f7dc51527/composer.json) | 8.3–8.5 | 8.4.27 | 12.5.14 |

The [Adobe on-premises rows](https://experienceleague.adobe.com/en/docs/commerce-operations/installation-guide/system-requirements)
allow PHP 8.3, 8.4 and 8.5 respectively, with Composer CLI 2.10, OpenSearch 3
and RabbitMQ 4.3 across these patches. The first two share MariaDB 11.8 and
Valkey 8.1; 2.4.9 calls for MariaDB 12.3 and Valkey 9. Adjacent patches can
change services: 2.4.7-p9 lists RabbitMQ 4.1. PHPUnit stays project-owned.

Restores passed platform checks and reindex with Composer 2.10.3 (lock freshness
warnings), MariaDB 11.4.13, OpenSearch 3.10.0 and Valkey 8.1.12. RabbitMQ
3.13.7 was available; message delivery remains unverified. These restore
versions are historical. `m2t init` prepares the selected images.
`unit`, `static`, `test`, `graphql`, `rest` and `soap` resolve the selected root and package again on
each invocation. Standalone `exec` still defaults to PHP 8.4. The installed
release smoke test independently verifies the approved PHP 8.4 and Minimum
pair for 2.4.9; ordinary 2.4.9 suites select PHP 8.5.

For development, `M2T_RUNNER_IMAGE`, `M2T_DB_IMAGE`, `M2T_AMQP_IMAGE` and
`M2T_VALKEY_IMAGE` may pin the exact selected reference or its verified
local image ID. Unset conflicting pins before switching stores. Restore
the matching manifest and lock together on version or platform errors.
Use `m2t logs` for private diagnostics. Never bypass Composer platform checks.

An engine change creates separate database storage. A changed application,
lock, runner or GraphQL baseline can create another writable generation.
Review `m2t --worktree <root> status` and preview
`m2t --worktree <root> down --scope graphql --sandbox-id <token> --dry-run`
before removing all generations owned by that selection. Use
`--scope integration` without a token for integration. Preserve ambiguous
resources and investigate ownership before cleanup.

## Reproduce a native selection

Static runs only `Magento\Test\Php\LiveCodeTest::testStrictTypes` (1 case,
1 assertion) in `PHP Coding Standard Verification` on all three pins.
Keep `dev/tests/static/phpunit.xml.dist` and its bootstrap. The bootstrap
requires PHPCS autoload even for this single rule. In patch order below,
the locks supply PHPCS 3.8.1 / 3.11.3 / 3.13.5, Magento coding standard
33 / 36 / 40 and Allure PHPUnit 2.1.0 / 3.1.0 / 3.2.0. PHPUnit 9 uses
an extension element; the later XML files use extension bootstraps.
Use the project's locked tools. Static needs only the runner.

Observed on the pinned store copies with Composer 2.10.3, RabbitMQ 4.3.9
and OpenSearch 3.10.0. Unit used only the runner, integration added MariaDB,
RabbitMQ and OpenSearch, and GraphQL, REST, SOAP and Functional also used Valkey.

| Magento | PHP | PHPUnit | MariaDB | Valkey |
| --- | --- | --- | --- | --- |
| 2.4.7-p10 | 8.3.38 | 9.6.15 | 11.8.10 | 8.1.13 |
| 2.4.8-p5 | 8.4.29 | 10.5.45 | 11.8.10 | 8.1.13 |
| 2.4.9 | 8.5.14 | 12.5.14 | 12.3.4 | 9.2.2 |

Expect 9 cases and 56 assertions per row across the seven selections,
with zero skips. Coverage is limited to these cases. Actual runner image IDs
depend on the build or installed release.

Functional runs one native MFTF case with one visible SKU assertion.
Only this command downloads the Linux amd64 browser image. Chromium and
ChromeDriver must both report `156.0.8078.149`. The platform manifest is
`sha256:261c996ee21706823719c9950ba7653752bd8eda9098a155802d4698bd9a412c`.

| Magento | MFTF | Codeception | module-webdriver | php-webdriver/webdriver |
| --- | --- | --- | --- | --- |
| 2.4.7-p10 | 4.7.5 | 5.0.13 | 3.2.1 | 1.15.1 |
| 2.4.8-p5 | 5.0.3 | 5.2.1 | 4.0.3 | 1.15.2 |
| 2.4.9 | 6.0.1 | 5.3.5 | 4.0.5 | 1.16.0 |

Use a disposable copy of [the fixture at `0216215`](https://github.com/rocker-code/m2t-magento-fixture/tree/0216215efa40e9216d97b117c570850beca24b7b)
on Linux amd64 with private state and an isolated Docker daemon. From the
fixture root, run `sha256sum -c db/magento-*/SHA256SUMS`. Select one store
as described in its README. For example, `magento-2.4.7` requires
`db/magento-2.4.7/dump.sql` and
`.m2t/templates/magento-2.4.7/env.php.template`. Change `magento_root`,
`graphql.dump` and `graphql.env_template` together. Preserve the selected
XML and installation paths. Apply that same pairing to `magento-2.4.8` and
`magento-2.4.9` for the other two rows. REST reads `phpunit_rest.xml.dist`
and SOAP reads `phpunit_soap.xml.dist` under `dev/tests/api-functional/`.
Both need the matching `framework/bootstrap.php` and `config/install-config-mysql.php.dist`.

All three SOAP jobs require PHP SOAP, `TESTS_WEB_API_ADAPTER=soap` and
`soap.wsdl_cache_enabled=0`. The locked laminas-soap versions are 2.13.0,
2.14.0 and 2.15.0 respectively. The private store enables URL rewrites so
all versions serve `http://m2t.test:8080/soap/default?wsdl=1&services=customerGroupRepositoryV1`.
Use a fresh report directory and dedicated token:

```sh
set -eu
root=$PWD
reports=$(mktemp -d)
token="native-${reports##*/}"
m2t --worktree "$root" init --json
m2t --worktree "$root" static --junit "$reports/static.xml" \
  app/code/Magento/Store/Model/StoreDimensionProvider.php
m2t --worktree "$root" unit --junit "$reports/unit.xml" \
  app/code/Magento/Store/Test/Unit/Model/StoreTest.php --filter '/::testSetWebsite$/'
m2t --worktree "$root" test --junit "$reports/integration.xml" \
  dev/tests/integration/testsuite/Magento/Store/Model/StoreTest.php \
  --filter '/::testLoad with data set #\d+$/'
m2t --worktree "$root" graphql --sandbox-id "$token" --junit "$reports/graphql.xml" \
  dev/tests/api-functional/testsuite/Magento/GraphQl/Catalog/ProductSearchTest.php \
  --filter '/::testFilterProductsByDropDownCustomAttribute$/'
m2t --worktree "$root" rest dev/tests/api-functional/testsuite/Magento/Customer/Api/GroupRepositoryTest.php \
  --filter testCreateGroupDuplicateGroupRest --resource Magento_Customer::group \
  --junit "$reports/rest.xml"
m2t --worktree "$root" soap dev/tests/api-functional/testsuite/Magento/Customer/Api/GroupRepositoryTest.php \
  --filter testCreateGroupSoap --resource Magento_Customer::group \
  --junit "$reports/soap.xml"
m2t --worktree "$root" functional M2tStorefrontProductTest --junit "$reports/functional.xml"
```

Check each exit status and fresh report. Expect one website assignment,
three store-load datasets (ID 1, `default`, `nostore`) and one product
filter case checking three products and their aggregations. REST runs a single
duplicate group case (6 assertions, including HTTP 400 and the JSON message
`Customer Group already exists.`) in a fresh disposable store. SOAP checks
the non-null ID returned by `customerGroupRepositoryV1Save` and the stored
ID, group code `Create Group SOAP` and tax class 3. Reject errors,
failures, incomplete or skipped cases. PHPUnit 9 retains native output
without the PHPUnit 10+ event tracer. The fixture's category tree includes
an extra category, so the dropdown case avoids a fixed category count.
Functional searches for Joust and follows the Joust Duffle Bag link to
verify `24-MB01`. A wrong visible value fails with exit 1; a browser
readiness failure exits 69. Inspect the private log by execution ID.
The release smoke keeps its own fixture and filter.

## Profile result

Success requires integer `schema` and `revision`, nonempty `magento`, `profile`,
`runner` strings and a `services` object with nonempty `db`, `search`, `amqp`
and `cache` IDs. All fields are required and non-null.

## Resolution rules

Use the existing selected Magento root. Read `composer.json` and any `composer.lock`
as regular UTF-8 JSON objects up to 2 MiB each. Prefer exact
`magento/product-community-edition` and `magento/product-enterprise-edition`
entries in `packages` or `packages-dev`. Both products, a `magento/magento2ce`
root version and exact product `require` pins must agree. Without a product lock,
the source version or a single exact requirement supplies the candidate. Other
application, framework and module versions have no authority. Check all pins
and ranges at patch precision. Use the complete numeric triple only for profile
lookup: `2.4.8-p4` selects `m248`, while `2.4.80` is unsupported.

Product requirements accept numeric `X.Y.Z` with optional `-pN` (positive N),
bare or with `=` or `==`. Compare components numerically: base < p1 < p9 < p10.
Bounds (`>`, `>=`, `<`, `<=`, `!=`), `^` and `~` also accept one or two
components, padding missing numbers with zeros. Caret fixes the prefix through
the first nonzero component supplied; tilde fixes major and minor for a triple,
major otherwise. Use `*`, `X.*` or `X.Y.*` for wildcards, commas or spaces for
AND, `|` or `||` for OR. Ranges and alternatives only check a candidate.
Unsupported syntax and requirements longer than 1024 characters fail closed.

On failure catch `project.Problem`: `code` and `str(error)` supply nonempty
strings (code and English guidance), with no profile. Preserve discovery errors.
For `invalid_metadata`, repair the indicated Composer document; for
`conflicting_version`, reconcile requirements and locks; for `ambiguous_version`,
supply exact evidence. Check coverage for `unsupported_version`. Restore the
reviewed package for `invalid_matrix`.

## Internal entry point

In an isolated host interpreter (`python3 -IB`), prepend the trusted checkout
or verified package's `skills/m2t-integration-tests/scripts/lib` to `sys.path`.
Pass the worktree path as data. For a selected 2.4.8-p4 product:

```python
import compatibility

assert compatibility.resolve(worktree) == {
    "schema": 2, "revision": 2, "magento": "2.4.8-p4", "profile": "m248",
    "runner": "php84",
    "services": {"db": "mariadb118", "search": "opensearch3",
                 "amqp": "rabbitmq43", "cache": "valkey81"}
}
```

Release tooling calls `compatibility.matrix(tagged_bytes)` before assembly.
The `runner-image` installer tests exercise both copies of the resolver.
