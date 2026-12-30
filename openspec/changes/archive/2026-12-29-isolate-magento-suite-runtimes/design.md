# Design

## Context

Producer contract freeze at `ecbcbe18a786f71d754db4b853e4bddbb1a0632f` (see proposal). Read the delivered issue sections and merged implementations together:

- #138 / PR #144: `compatibility.resolve_root` selects exact evidence offline, returning schema/revision 1, magento, profile, runner and service IDs or `project.Problem`. Keep its error codes and guidance.
- #139 / PR #146 and #140 / PR #231: verify schema 2 catalog, revision 1, all nine IDs, package binding, platform, digests and labels. Resolve active package each time; `image_catalog.read` returns ref/platform. Preserve historical installs, default php84/Minimum pair and standalone exec.
- #141 / PR #249: `project_images.resolve_and_prepare(project, app, suites)` gives selection, role records (ref/platform/id) and distinct image counts. Source builds use immutable IDs. Init v1 runtime can be null or report magento/profile and pulled/built/reused; capabilities describe static inputs. Neither counts nor capabilities prove execution.
- Public `rocker-code/m2t-magento-fixture` #1 / PR #3 merge `0216215efa40e9216d97b117c570850beca24b7b`: verified local revision, v1 paths, locks and test sources. Restore used MariaDB 11.4.13 and PHP 8.4 for 2.4.9. Use the reviewed runtime targets below; all execution evidence remains pending.

| Store / exact Magento | Profile / PHP | Locked PHPUnit | MariaDB | Valkey |
| --- | --- | --- | --- | --- |
| magento-2.4.7 / 2.4.7-p10 | m247 / 8.3 | 9.6.15 | 11.8 | 8.1 |
| magento-2.4.8 / 2.4.8-p5 | m248 / 8.4 | 10.5.45 | 11.8 | 8.1 |
| magento-2.4.9 / 2.4.9 | m249 / 8.5 | 12.5.14 | 12.3 | 9 |

Composer 2.10 throughout; OpenSearch 3 and RabbitMQ 4.3 for integration and GraphQL; Valkey only for GraphQL.

## Goals / Non-Goals

Keep profile resolution common to checkout and installed suites, with no second matrix, saved init selection or fixture-specific CLI branch. Preserve existing command, timeout, output and credential boundaries. CI orchestration belongs to #122.

## Decisions

1. In `skills/m2t-integration-tests/scripts/lib/` pass validated suite names to #141 after project discovery. Check explicit overrides against policy before reuse. Bind role IDs through `image.sh`, `search_runtime.py`, `instance.sh`, `cmd_batch.sh` and Compose (`instance`, `graphql`, `shared-database`). Independent fallbacks currently select MariaDB 11.4, RabbitMQ 3.13 and Valkey 8.1. Check live image IDs, versions and readiness against the selected records. Verify installed metadata inside the isolated runner against the lock and source, including service-free unit; reject drift between discovery and snapshot.
2. Extend existing `dependency_revision.py` manifest/lock/immutable runner and local input identity only for missing compatibility dimensions. Keep compatible exec/unit reuse. Key mutable generations by canonical owner, suite, sandbox and relevant profile inputs. Under lifecycle locks check labels, actual mounts and persisted identity before attachment. Partition `shared_database.py` process and volume by engine identity and configuration; allocate independent tenants. Include dump/template, service and search configuration in GraphQL validity. Invalidate stale baselines and rebuild indexes before HTTP testing. Retain prior ownership records for scoped cleanup after switches. A global reset risks destroying peers.
3. Adapt `runner/bin/m2t-effective-phpunit.php`, suite launchers, `runner/php/m2t-live-progress.php` and `runner/bin/m2t-junit-executable` to actual locked capabilities. Generate private XML, preserve bootstrap and filters, gate incompatible flags/extensions, keep progress bounded and retain native status before report handling. Check fresh per-run reports for intended class, method, dataset, positive execution and assertions.

## Risks / Trade-offs

- Release proof: `scripts/smoke-released-search.sh` and `scripts/verify-consumer-search.py` bind a live runner to the published php84 pair; m249 selects php85. Keep release verification independent and unchanged. Check the actual release fixture and pair before integration; escalate any incompatible binding for explicit review before delivery. Never introduce a silent fallback, weaken the verifier or claim release proof from candidate runs.
- Fixture restore and synthetic tests can hide incompatibility. Use clean disposable Linux amd64 roots, no personal credentials. Check `db/<store>/SHA256SUMS` for all six inputs per row before editing only `.m2t/config.json` fields `magento_root`, `graphql.dump` and `graphql.env_template` together per pinned README. Keep XML and install selectors. Reconfirm selected source, lock, dump and template hashes after selection. Stop on producer drift or unresolvable platform constraints.

## Engineering assessment for delivery

The approved proposal at `25fced4` selects the runtime automatically from
the existing v1 inputs (P04, P11, P12). The user-facing contract is the
selected native Magento test, its exit status and its evidence (P03).
The installed release smoke alone selects the verified catalog PHP 8.4
runner for the existing 2.4.9 release pair. Ordinary 2.4.9 execution uses
PHP 8.5. Both paths check the lock and installed runtime.

For P01 and P08, compare the same filtered case before and after dependency
publication, separating image preparation from suite elapsed time. Record
the concurrent load and storage scope. Retaining incompatible generations
costs disk and can increase peak memory when stores overlap. It lets the
previous selection remain recoverable without reopening its database files
under a different engine (P02, P06, P07, P09). Reuse compatible immutable
dependencies and database processes; retain separate writable data. Preview
scoped teardown and refuse ambiguous ownership. For P05 and P10 keep raw
output and credentials private; report counts, versions and run identifiers.

## Evidence matrix

Paths below are relative to each selected Magento root; use exact method filters and verify datasets against each pin. These are discovery candidates; record proven equivalents if patch differences require them.

| R1 command | Native path | Class, method filter and expected outcome |
| --- | --- | --- |
| unit | `app/code/Magento/Store/Test/Unit/Model/StoreTest.php` | `Magento\Store\Test\Unit\Model\StoreTest::testSetWebsite` sets website ID 2 |
| test | `dev/tests/integration/testsuite/Magento/Store/Model/StoreTest.php` | `Magento\Store\Model\StoreTest::testLoad` loads default store ID 1; check provider cases |
| graphql | `dev/tests/api-functional/testsuite/Magento/GraphQl/Catalog/ProductSearchTest.php` | `Magento\GraphQl\Catalog\ProductSearchTest::testSearchAndFilterByCustomAttribute` checks three matches and filter layers; independently confirm seeded catalog and isolated index |

| Risk / consumer assumption | Focused sample → proof |
| --- | --- |
| R1/R3/R6 role mapping and override rejection; init stubs use m248 | Extend `tests/live/project_initialization.py`, `tests/cli/unit.bats`, `tests/cli/instance.bats` and `tests/compose-config.sh`; simulate conflict, changed package, missing image and timeout → nine actual filtered runs plus selective recovery |
| R2/R4/R5 shared process, mounts and indexes survive switches | Extend `tests/cli/shared-database.bats`, `tests/cli/graphql-identity.bats` → `tests/live/shared-database.py`, `tests/live/graphql-state.sh` and new multi-store lifecycle exercise since single-store probes cannot establish peer survival |
| R1/R7 current `tests/fixtures/phpunit10` misses two generations | Extend `tests/runner/unit.bats`, `tests/runner/live-progress.bats`, `tests/runner/graphql-phases.bats` → real positive cases and a disposable failing assertion per lock |
| Shared consumers `e2e.py` uses 11.4 default; exec supports independent runner | `tests/cli/e2e.bats`, `tests/cli/exec.bats`, `tests/live/e2e-isolation.sh` and installer regressions; preserve standalone behavior |

## Migration Plan

Keep v1 files and version persisted runtime identities. Treat unverified old state as incompatible. Roll back via the prior verified CLI with its own compatible state; retain ambiguous resources for owner review. Never migrate database volumes in place.
