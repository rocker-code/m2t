# Tasks

> Project names, local paths and test identifiers are anonymized where applicable.

## 1. Scoped index preparation

- [x] 1.1 Extend runner index observation for the supported GraphQL allowlist; apply native realtime mode only to scheduled registered members after usable setup/DI and include them in materialization. Extend `tests/runner/graphql-phases.bats` for exact targets, ordering, missing optional indexers, already-realtime reuse, and mode/observation/reindex failure before readiness.
- [x] 1.2 Record a distinct durable pending mode attempt before any mode mutation. In `tests/runner/graphql-phases.bats`, simulate interruption after unsubscribe removes a changelog/schema object but before mode save/final setup receipt; leave `setup.attempt` absent and the old mode visible. Rerun preparation and assert scoped reset guidance, no source dump import, no config import or setup upgrade, no implicit retry and no READY/admission without verified recovery. Preserve the existing interrupted-upgrade/DI cases.
- [x] 1.3 Bind policy, SQL hash and search digest to one verified baseline publication and keep other scope inputs stable. Extend phase tests and `tests/live/graphql-state.sh` for policy-less/mismatched markers and mixed or partial publications; document the exact scoped reset recovery in existing GraphQL documentation.

## 2. Lifecycle gates

- [x] 2.1 Verify modes with database/search evidence at warm prepare, test admission, fast-path hygiene and immediate/deferred restore; preserve quarantine and PHPUnit exit status. Extend `tests/runner/graphql-hygiene.bats` and phase coverage for compatible drift/restoration, verification failure and unchanged fast path; run the existing search digest and GraphQL command cases.

## 3. Candidate proof

- [x] 3.1 Complete pre-flight and run the matrix below with the exact candidate CLI/image. Require all three unchanged native methods, durable integrity proof, distinct warm versus recovery evidence, exporter mode and isolation checks. Keep the owned live scope for the next workflow stage.
- [x] 3.2 Run full local Bats and affected runner checks below; preserve the repository's hosted runner-image gates and record precise results rather than substituting local output for hosted proof.

## Acceptance and risk matrix

| ID | Acceptance or risk | Layer / evidence required | Status |
| --- | --- | --- | --- |
| T1 | Scheduled dump → fixture search succeeds without test changes | Magento live: pinned `dev/tests/api-functional/testsuite/Magento/GraphQl/Catalog/ProductSearchTest.php --filter testSearch`; require `testSearchAndFilterByCustomAttribute`, `testSearchAndSortByRelevance` and `testSearchWithFilterWithPageSizeEqualTotalCount` present and passing; correlate all passing JUnit cases with the verified run ID, candidate SHA/image ID and pinned source SHA/fingerprint. | Passed: three native methods, 54 assertions; cold candidate JUnit and run verified. |
| T2 | Correct mode/materialization before READY; unchanged clean repeat avoids mode switch/full reindex | `tests/runner/graphql-phases.bats` and live identical selection with same token. Correlate stage evidence with hygiene/recovery (a repeat must not call recovery “clean reuse” merely because it passes); check actual modes, successful materialization, and index/search evidence; an empty-namespace or metadata-only digest alone cannot prove materialization. | Passed: initial materialization; identical warm preparation without mode switch or reindex. Post-fixture restore measured separately. |
| T3 | Dirty fixture / live drift recovery; interrupted/failed preparation leaves no attestable READY | `tests/runner/graphql-hygiene.bats`, phase tests, `tests/live/graphql-state.sh`, `tests/live/graphql-search-digest.sh`; live selected scoped recovery and repeat demonstrate restored modes and search behavior. Prefer native fixture-run hygiene evidence; if needed, scoped read-only db:sql marks DIRTY and exercises the recovery path separately from clean warm reuse. | Passed: fixture restore and separate scoped SQL-triggered deferred recovery; lifecycle and candidate image checks. |
| T4 | Unsupported/out-of-policy exporter untouched; no integration/development drift; reset stays scoped | Assert `sales_order_data_exporter` remains scheduled in the fresh and restored owned GraphQL DB. Use existing scope/identity coverage and same candidate against integration `dev/tests/integration/testsuite/Magento/Elasticsearch/Controller/QuickSearchTest.php --filter testQuickSearchWithMinimumTermsToMatch`; compare the integration scope before/after a reset of the owned GraphQL token. Diff the disposable source and original checked-in dump/config/native bytes; no development stack run. | Passed: seven realtime views and exporter scheduled; integration native control and database observation before/after scoped GraphQL reset; pinned files unchanged. |
| T5 | Interrupted mode mutation is not Magento setup | `tests/runner/graphql-phases.bats`: simulate separate pending mode state, changed changelog/schema and unchanged saved mode; resume must not import dump, run upgrade or publish READY. Require explicit reset for the affected token. | Passed: SIGKILL at modeled schema mutation; restart refuses without setup, import or test admission. |
| T6 | Legacy policy, mixed attestations and lifecycle failures are actionable and fail closed | Phase and state/hygiene tests reject incompatible and mixed policy/SQL/search publications and prevent test admission, including cases with an existing setup-attempt marker. `tests/cli/graphql-command.bats` and `tests/cli/graphql-identity.bats` guard original contract. | Passed: legacy/partial/mixed proof and failure guards in phase, hygiene, image and CLI checks. |

## Live pre-flight

- Pinned consumer: `58c7c64a286eebaeba04659d22f08fdb869414ca`, Magento base and product-community-edition both 2.4.8-p4. Git objects verified: `docker/db/dump.sql` blob `4691fba8a33658ccfdf6518495ffa29d516b1bc0`, `src/composer.lock` blob `fbd83202b8074a051cafb7e59395685101c86baa`. The scheduled modes are already in the dump; do not patch it.
- Source/discovery: `src/dev/tests/api-functional/phpunit-rancho-graphql.xml.dist` is tracked; the runner supplies its private effective config (native install disabled, cleanup enabled). The two regressions use `Magento/Catalog/_files/products_with_layered_navigation_custom_attribute.php` and `products_for_relevance_sorting.php`; the third selection uses `category.php` and `multiple_products.php`. Their rollback files and `Magento/Indexer/_files/reindex_all_invalid.php` exist under `src/dev/tests/integration/testsuite/`. Magento owns fixture install/rollback; M2T owns HTTP quiescence and database/search hygiene. Verify discovery of all three methods (actual JUnit is authoritative).
- Local observations: Docker daemon and Compose v5.8.0 respond; ordinary OpenSearch image `opensearchproject/opensearch:3` is cached. Composer auth file exists (availability, not credential validity). Global read-only `m2t doctor` returned 78 for unrelated stopped-resource liveness uncertainty. At Apply, run candidate `doctor` against the new checkout and distinguish global UNKNOWN from selected-resource status. Preserve unrelated resources; block the live run if its own scope/prerequisites cannot be verified. Recheck RAM, disk and no conflicting workload before boot. /tmp is RAM-backed and was close to capacity; place the new consumer copy and private state on the home filesystem.
- Use the existing dedicated clone `/path/to/issue60/fixture` (clean pinned HEAD rechecked; no sandbox allocated at planning handoff), with its own private state and unique scenario token. Do not clone again or select a regular consumer worktree or a #58/#59 path. Record canonical checkout, checkout/runner ownership, exact token, SHA, and run/log references at handoff. Confirm the candidate runner's PHP 8.4, Composer 2, locked packages/platform and PHPUnit 10.5.63 (locked packages-dev) before full functional boot. Confirm M2T uses the selected checkout as read-only input and `/app` as sandbox snapshot; verify the source fingerprint against the run record. Regular preparation rebuilds or uses its own content-keyed vendor; no host `composer install` and no credentials moved into the test copy.

### Proposed local commands (Apply)

Run from the verified M2T issue worktree on the implementation revision. Keep private reports outside tracked checkouts. For final evidence use clean, exact candidate HEAD.

```bash
set -euo pipefail
umask 077
candidate=$(git rev-parse HEAD)
image="m2t-issue60:${candidate}"
m2t="$PWD/bin/m2t"
source_sha=58c7c64a286eebaeba04659d22f08fdb869414ca
lab=/path/to/issue60
magento="$lab/fixture"
token="issue60-${lab##*.}"
test -z "$(git status --porcelain --untracked-files=all)"
test -r "$magento/src/composer.json"
test "$(git -C "$magento" rev-parse HEAD)" = "$source_sha"
test -z "$(git -C "$magento" status --porcelain --untracked-files=all)"
docker build -f runner/Dockerfile -t "$image" .
image_id=$(docker image inspect "$image" --format '{{.Id}}')
printf 'm2t=%s\nrunner=%s\nmagento=%s\n' "$candidate" "$image_id" "$source_sha"
export M2T_RUNNER_IMAGE="$image" XDG_STATE_HOME="$lab/state"
docker compose version
doctor_rc=0
"$m2t" --worktree "$magento" doctor >"$lab/doctor.log" 2>&1 || doctor_rc=$?
printf 'doctor exit: %s\n' "$doctor_rc"
cat "$lab/doctor.log"
```

Assess the recorded result before continuing. Exit 78 with only global resource uncertainty does not identify a defect in the selected checkout: confirm `selected-resources` is OK and all essential selected prerequisites are proven before proceeding. A selected-scope or essential prerequisite failure blocks live execution. Do not reset or remove unrelated resources.

```bash
"$m2t" exec -- php -v
"$m2t" --worktree "$magento" exec -- composer check-platform-reqs
"$m2t" --worktree "$magento" exec -- vendor/bin/phpunit --version
path=dev/tests/api-functional/testsuite/Magento/GraphQl/Catalog/ProductSearchTest.php
run_search() {
  "$m2t" --worktree "$magento" graphql --adapter rancho --sandbox-id "$token" \
    --tag issue=60 --tag stage=apply --junit "$lab/$1.xml" --timings "$lab/$1.tsv" \
    "$path" --filter testSearch
}
run_search cold
run_search warm
```

For each announced run ID, save the output of `"$m2t" runs show "$run_id" --json` privately and run `"$m2t" runs verify "$run_id"`. Correlate successful terminal status, all required non-skipped JUnit cases, the candidate commit and immutable image ID, the selected Magento HEAD and stable source fingerprint at snapshot and completion, and preparation/hygiene stages. Verify current source identity with `"$m2t" --worktree "$magento" runs fingerprint --run "$run_id" --json`. Record the test selection, exact token and private log path with the IDs. Neither artifact integrity nor mode/digest metadata alone proves live success.

After the clean repeat, observe the selected GraphQL DB through the public interface. This read intentionally marks only that scope DIRTY. Preserve the observed seven disabled (realtime) views and enabled exporter; prove the next run recovers compatible state. If native fixture hygiene already restored state, record its restore separately.

```bash
"$m2t" --worktree "$magento" db:sql --scope graphql --sandbox-id "$token" \
  'SELECT view_id, mode FROM mview_state WHERE view_id IN ("cataloginventory_stock","catalog_category_product","catalog_product_category","catalog_product_attribute","inventory","catalog_product_price","catalogsearch_fulltext","sales_order_data_exporter") ORDER BY view_id' \
  > "$lab/owned-modes.xml"
run_search recovery
"$m2t" --worktree "$magento" test \
  dev/tests/integration/testsuite/Magento/Elasticsearch/Controller/QuickSearchTest.php \
  --filter testQuickSearchWithMinimumTermsToMatch
# Only on the owned disposable token, for the scoped-reset acceptance:
"$m2t" --worktree "$magento" reset --scope graphql --sandbox-id "$token"
run_search reset
```

Compare candidate GraphQL modes after recovery/reset and integration state before/after the reset. Verify each run. No reset/down as routine handoff.

```bash
tests/run.sh tests/runner/graphql-phases.bats tests/runner/graphql-hygiene.bats \
  tests/cli/graphql-command.bats tests/cli/graphql-identity.bats
tests/live/graphql-state.sh "$image"
bash tests/live/graphql-search-digest.sh "$image"
tests/image-smoke.sh "$image"
bash tests/compose-config.sh "$image"
tests/run.sh
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests/installer -p '*_test.py'
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests/benchmark -p '*_test.py'
```

Also run the existing ShellCheck/static checks from `.github/workflows/runner-image.yml`; keep hosted jobs on the exact PR HEAD. If the native failure repeats, compare with the #59 reproduction or rerun the base CLI/image in a distinct equivalent disposable scope and record the comparison separately from candidate proof.

## Workflow follow-up

- Read and follow the rendered official OpenSpec 2.2.0 Verify skill at `/tmp/opencode/m2t60-verify.1jREoS9u/SKILL.md` after implementation; the core profile does not generate it in the checkout. Do not change the profile or config.
- Strictly validate and archive on the feature branch during delivery. Reverify required final gates on the clean archived/PR commit and keep results outside that commit.
