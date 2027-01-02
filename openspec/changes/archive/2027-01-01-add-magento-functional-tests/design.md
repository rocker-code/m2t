# Design

## Context

See [proposal](proposal.md). At `da32451ce0e52acfdb18e3828d393728b4858aab`, REST and SOAP already prepare isolated stores and dispose of them under lock. `cmd_graphql.sh` routes other non-GraphQL calls through a REST probe and API PHPUnit. `scripts/compose/graphql.yaml` gives the application network access to services and routes HTTP through `pub/index.php`. None of these checks proves a browser saw a product.

### Frozen producer contract

[Fixture #1](https://github.com/rocker-code/m2t-magento-fixture/issues/1) shipped in [PR #3](https://github.com/rocker-code/m2t-magento-fixture/pull/3). Freeze [0216215efa40e9216d97b117c570850beca24b7b](https://github.com/rocker-code/m2t-magento-fixture/tree/0216215efa40e9216d97b117c570850beca24b7b). Each tracked `magento-<line>/composer.json` and `composer.lock` supplies this binding:

| Line | Patch / profile / runner | MFTF | Codeception | module-webdriver | php-webdriver/webdriver | PHPUnit |
| --- | --- | --- | --- | --- | --- | --- |
| 2.4.7 | 2.4.7-p10 / m247 / php83 | 4.7.5 | 5.0.13 | 3.2.1 | 1.15.1 | 9.6.15 |
| 2.4.8 | 2.4.8-p5 / m248 / php84 | 5.0.3 | 5.2.1 | 4.0.3 | 1.15.2 | 10.5.45 |
| 2.4.9 | 2.4.9 / m249 / php85 | 6.0.1 | 5.3.5 | 4.0.5 | 1.16.0 | 12.5.14 |

Each root pairs with `db/magento-<line>/dump.sql` and `.m2t/templates/magento-<line>/env.php.template`. All three dumps match `SHA256SUMS` and contain simple product 1, name `Joust Duffle Bag`, SKU `24-MB01` and store 1 rewrite `joust-duffle-bag.html`. Validate nonempty strings through the rendered store; never depend on fixed numeric IDs, translated labels, prices, dates or timezone. Under `app/code/Magento/`, `Search/Model/QueryFactory.php` uses `q`, `CatalogSearch/Test/Mftf/Page/StorefrontCatalogSearchPage.xml` identifies `/catalogsearch/result/`, `Catalog/view/frontend/templates/product/list.phtml` renders `.product-item-link`, and `Catalog/view/frontend/layout/catalog_product_view.xml` plus `templates/product/view/attribute.phtml` expose `.product.attribute.sku .value`.

M2T owns the XML journey, browser policy and verdict. The producer supplies data and storefront code. `NavigateJoustDuffleBagEntityTest.xml` also exercises prices, gallery and fullscreen controls, and `StorefrontAdvancedSearchByNameTest.xml` creates data. Neither is an exact guest search-to-SKU check. No producer edits, new account, privileged setup action or new fixture release is needed. Source checks establish the inputs only; live behavior remains to be proved.

## Goals / Non-Goals

**Goals:** One reproducible guest flow, plus user-authored tests within the same safe subset. Share application preparation, evidence safeguards and lifecycle ownership. Make the expensive browser optional for all existing users.

**Non-Goals:** Arbitrary MFTF suites, project hooks, Admin/API data setup, broad XML merging, remote browser grids, new user settings, host tools for test execution or changes to external E2E, installation channels and release authority.

## Decisions

### 1. Select before provisioning

```text
m2t [--worktree <root>] functional <target> [--junit <new-host-file>]
m2t functional --help
```

Use `cli.sh`, `cmd_graphql.sh` and `project.py`. Keep v1 discovery and matching `graphql` install configuration, dump and template. Check the tracked inputs, lock, safe export destination and target before acquiring images. Clear inherited run, job, capture and cleanup state. Refuse endpoint, proxy, driver, browser, credential, version and runtime overrides. Retain normal vendor preflight and builder-only confinement. Public fixtures use an isolated HOME with an empty Composer object. Never provide a store login, developer settings or credentials to MFTF or the browser.

- `M2tStorefrontProductTest` selects one reviewed XML asset shipped inside the candidate runner. It opens `/catalogsearch/result/?q=Joust`, clicks the visible product link by name and asserts `24-MB01` in the visible product SKU element. Verify the product page transition. The readiness probe cannot perform or count these steps.
- Otherwise accept one literal `app/code/<Vendor>/<Module>/Test/Mftf/Test/*Test.xml` relative to `magento_root`. Preserve spaces in paths and case. Require one simple ASCII test identifier ending in `Test` matching the basename, distinct from the reserved name. Limit XML size and depth. Allow descriptive literal annotations, unique step keys, a root-relative `amOnPage`, a `click` and a following selector-scoped `see` with nonempty text. Reject alternate authorities, unsafe encodings, active content, interpolation, skip/merge/inheritance, data, helpers, hooks, arbitrary steps or flags, external references and links. Validate every attribute including annotations against safe literal forms before generation. Preserve the selected bytes and recheck their digest at use.

### 2. Isolate discovery as well as output

Verify the installed files and executables against the lock alongside `m2t-verify-suite.php`. Use the selected runner and a fresh physical scratch project with a private writable copy of the verified dependencies needed for generation and execution. Keep shared vendor read-only. MFTF's `BuildProjectCommand` places support under the package and runs the actor build. Preserve required autoload paths while excluding unselected test roots, Composer test declarations, helpers and caller configuration. Validate the effective discovery set, including registered and vendor modules. Run with a minimal environment, fixed paths, fresh acceptance configuration derived from the locked templates and no user-supplied bootstrap or environment files.

Use native `vendor/bin/mftf build:project` and `vendor/bin/mftf generate:tests --force <name>` for that definition alone. All three `ModuleResolver` versions can bypass authenticated module lookup with force, but aggregate paths first. An unrestricted project scan could merge a duplicate test. Require generation success, one new `_generated/default/<name>Cest.php`, expected namespace, class, method, ordered actions and no unexpected hooks or executable output. Compare semantic identity across fresh runs; bind actual file digests per run. Use locked `vendor/bin/codecept` with the generated functional configuration and exact Cest, under finite build and execution deadlines. Preserve the native MFTF WebDriver module. Never synthesize PHP tests, drive the journey separately, reuse an existing Cest or retry with broader discovery.

### 3. Reuse the store; isolate the browser

Use a fresh `functional-<32 hex>` job in the internal GraphQL scope and a distinct `functional-…` execution. Extend `m2t_functional_execute`, `m2t-sync` and `m2t-graphql prepare` explicitly: retain manifest, install, dump, template, tenant, DI, index and base-URL checks. Split out application preparation where it currently assumes API PHPUnit XML. Functional has its own generation, storefront readiness and execution branches. Preserve existing API and GraphQL probes, XML, hygiene, registry and E2E routes.

Serve only the disposable site's public frontend at `http://m2t.test:8080/`. Route storefront requests through Magento and serve required static assets and media with correct types using a Functional-only router. Confine filesystem access to safe public assets; reject traversal, unsafe links, source and executable downloads. Bound storefront, index, asset, driver and session probes separately from the test. Check actual usable pages and session capabilities. A listening port is insufficient.

```text
locked MFTF in runner  --> private WebDriver channel --> headless browser
job storefront         <-- fixed HTTP channel        <-- browser requests
```

Use an unprivileged browser container with networking disabled, bounded CPU, memory, shared memory, process count and fresh profile. Override the upstream startup to use only the pinned driver and browser. Disable extra services, downloads and remote debugging listeners. Give it only job-specific socket storage, never application mounts, host ports, Docker control, service networks or database settings. Use two private Unix socket channels with fixed peers and bounded local bridges. The application end forwards only to the verified storefront; it must never resolve a client-supplied destination. Keep driver control separate from page traffic. An internal application bridge alone exposes peers and can expose the host gateway.

Enforce origin before requests, including redirects, popups, scripts and subresources. Use a mandatory fixed browser proxy with implicit local bypass removed, reject tunnels and any authority other than the exact sandbox scheme, host and port, and block other navigation schemes at the browser. Reject ambiguous addresses, userinfo, alternate loopback representations and control URLs. Fail closed on missing enforcement, denied navigation or changed capabilities. Test with real denied requests and an observed destination that receives nothing; a final URL comparison cannot prevent a prior leak.

### 4. Acquire one upstream pair on demand

Pin `docker.io/selenium/standalone-chromium` Linux amd64 manifest `sha256:261c996ee21706823719c9950ba7653752bd8eda9098a155802d4698bd9a412c`, image config `sha256:a3a4136e66fa3ca23ce5f67ae89bf788c81a7bd42930bfd293b904fa8cdd705b`. Public registry metadata identifies Chromium and ChromeDriver `156.0.8078.149` for all three rows. Require anonymous digest acquisition, platform, repository digest, actual image ID, executable versions and observed headless session verification. Never trust tags or metadata alone.

Place this Functional-only constant in existing verified `image_catalog.py`, check its installed inventory hash before use and reuse `project_images.py` acquisition and locks. Include the pair in job runtime identity before ownership and validate it separately from database/service probes. Avoid adding a tenth profile variant, a published image or browser layers to every PHP runner. `runner/Dockerfile` already copies `runner/bin/`; keep new runner support and XML there. Keep host logic in existing packaged libraries and compose resources. `scripts/distribution.py` and `scripts/install.py:check_previous` require exact inventories. Preserve `PACKAGE_MODES`, catalog schema 2/revision 2, approval pair, previous pins and bootstrap behavior. Test anonymous upgrade from `v0.4.4` (`cc00703de880b79204e1ea2d31c24622fd7ec130`), repeat and rollback with the verified candidate package. No browser pull during installation, help, init or other suites.

### 5. Bind evidence and disposal to one execution

Before allocation, hold admission and exclusive job locks and bind worktree, suite, job, execution, environment generation, expected images, channels and mounts in the private owner record. Extend `lock.sh`, `runtime_environment.py`, `environment_lifecycle.py` and `lifecycle_cli.py` only for verified Functional ownership. Register cleanup before startup. Capture immutable container identities as created, check socket ownership and peer references, and reject collisions. Stop browser, bridges, HTTP and runner by verified identity, re-inventory and prove quiescence before removing owned resources and the database tenant. Keep existing deletion intent and retry semantics for partial startup or disposal. Never remove unknown resources. Give exact worktree/job recovery guidance and support the cell's bounded always-run cleanup using the same disposal path.

Correlate fresh native Codeception events and JUnit with the exact generated file, class, method, ordered steps and successful WebDriver operations in the same session. Verify the actual click, resulting origin and visible text assertion against the selected XML; reject hidden-only text and setup activity. Bind observation and report digests to this job. Check bounded regular single-owner files, timestamps, one case, positive actual assertions, totals, final process status and completion. Distinguish native assertion failure from a driver error. Rebuild safe JUnit from verified fields only, exported without overwrite outside the checkout. Keep raw reports, diagnostics and screenshots private; dispose of scratch. Use existing output capture, `logs.py`, private `functional.json` plus terminal receipt and disposal proof. Preserve `m2t.run` v1.

Execution stdout stays empty. Bound stderr to outcome, phase, ID, proven counts, available duration, private log availability and correction. Preserve the first failure through finalization.

| Outcome | Example or rule | Exit |
| --- | --- | --- |
| Verified | `M2T: passed \| 1 executed` plus actual assertions | 0 after finalization |
| Invalid target | `Select one Functional test. See m2t functional --help.` | 64 |
| Empty or skipped-only after zero | `No matching tests ran. Check the selected functional target.` | 64 |
| Setup or generation | `MFTF generation failed. Check the selected XML and locked tools.` | 78; preserve vendor 70 and platform 76 |
| Readiness | `Functional browser unavailable. Check the sandbox services.` | 69 |
| Assertion | `Functional assertion failed: M2tStorefrontProductTest.` | native 1 with proof |
| Execution or invalid proof | `Functional execution failed. Check the private log.` | native nonzero or 78 after zero |
| Finalization | Identify export, capture, cleanup or interruption | nonzero; export 74, catchable interruption 130 absent earlier failure |

### 6. Extend one evidence pipeline

Use `tests/live/native-suites.py` and `matrix_cell.py` with the existing detached fixture preparation, allowed selection edit, checksums, candidate builds, `init --json`, fresh HOME, attempt separation and post-run checks. Verify private evidence independently against the candidate XML, lock, actual runtime, native and exported reports, process and disposal. Freeze each exact positive assertion total from successful live runs before enabling CI and reporting. A controlled wrong SKU in a separate disposable project XML must fail the same native assertion and cannot count as F1.

Keep the v1 envelope. For Functional alone add a closed `runtime.functional` object with required nonempty strings `test`, `mftf`, `codeception`, `webdriverModule`, `phpWebdriver`, `browserDigest`, `imageId`, `browserVersion`, `driverVersion` matching the independently expected values above. Keep the common image and service maps unchanged for the equivalent store. Preserve null runtime and zero counts for errors before observation. Validate keys, types, pins, counts, status, job, attempt, trusted revision and candidate binding in `matrix_gate.py`. Do not expose arbitrary targets, URLs, page data or raw logs.

Add `functional` / `Functional` to `runner-image.yml` with the same trusted read-only eligibility, independent retries and fail-fast disabled. Require 21 unique successes. Keep the four owned image transfers, previous eighteen checks, security scans, protection and installed release proof. `scripts/site/matrix_report.py` consumes the same trusted main snapshot and seven-day freshness boundary. Update both summary surfaces, translations and accessible states without hard-coded passes.

## Risks / Trade-offs

- [Cold pull and private dependency copy] → Only Functional pays the roughly 1 GB compressed browser download on a miss. Measure cold and warm transfer, scratch storage, memory, CPU, setup, generation, browser, execution and cleanup; reuse only verified immutable inputs.
- [Runtime differences] → Prove actor build, generated identity, browser confinement and assertion totals per pin before claims. If a pin cannot run safely, block that cell and report the incompatibility.
- [Interrupted cleanup or large private failures] → Bound each phase and output, measure success and repeated-failure summary size, preserve primary failure and private evidence, and retry cleanup only under verified ownership.

## Migration Plan

Record the CLI contract on #127 before implementation. Qualify the three stores locally before enabling the row. No project migration or new release channel is required. Retain previous verified installations for rollback; a missing Functional proof blocks promotion of this candidate.
