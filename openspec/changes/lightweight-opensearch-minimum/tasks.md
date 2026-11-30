# Tasks

## 1. Keep verified packaging and distribution

- [x] 1.1 Retain the Minimum recipe, installer pairing and tag release gates; remove stale Full/profile directions and stale transitional CI inputs. Revalidate image smoke and bad checksum, installer and publication tests. Confirm the authorization, exact-revision read-only installed-consumer proof, license/security and provenance checks, and no alias promotion without proof; the actual publication is a separate release step.

## 2. Reduce runtime to one Minimum path

- [x] 2.1 Simplify the resolver, Compose paths and grouped-test evidence to Minimum only. Reject unsupported Docker server platform and nonempty legacy image/profile settings early with actionable diagnostics; keep heap validation/override. Verify both rendered scopes, bad inputs, effective batch identity and search-free unit/exec using existing tests.
- [x] 2.2 Remove in-place profile/adoption logic, transition records and runner/SQL/reindex helpers/tests listed in the design. Keep only the read-only selected-scope guard and existing startup/readiness/lifecycle wiring. Test that wrong image/backing, absent search with unproven legacy state, activity and foreign ownership stop before service or DB mutation. Verify #60 phase/hygiene and preexisting SQL/integration guards remain intact.
- [x] 2.3 Update `docs/README.quickstart.md`, global installation and existing skill/CLI guidance: one distribution, heap, architecture/plugin limitations, exact scoped preview/retirement/recreation and non-automatic cleanup. Verify documented commands and that the startup guard does not gate `down`/`reset`.

## 3. Validate one real fresh path and one explicit retirement path

- [ ] 3.1 Run the fresh, warm, legacy and comparable memory proofs below on the narrowed candidate. Check exact artifact/result provenance; do not use historical evidence of profile switching to close the new legacy-protection acceptance.
- [x] 3.2 Rerun repository CI checks on the final candidate: ShellCheck, installer and benchmark Python suites, Bats, runner and Minimum image smoke, benchmark PHP syntax and Compose render; also run GraphQL baseline/search-digest helpers and scoped lifecycle regressions.

## Pre-flight

Use the reviewed candidate checkout's `bin/m2t`, exact runner/search image identities and a fresh, isolated ext4 fixture of Rancho Magento 2.4.8-p4 at `4262823d4b9887d59a69fcae0de34fdaa92cf97c` for both hosted arms (exact published SHA; do not follow a moving branch). Verify clean source, committed dump, template, Composer lock and native selections; verify read-only `/src` mount and private `XDG_STATE_HOME` with exact scope/job. Run Docker server/Compose/Buildx checks, selected `doctor`, PHP/Composer platform and PHPUnit checks using candidate `exec`; confirm read credentials privately and RAM, disk, swap and cgroup headroom. Run arms sequentially with isolated fixture state; do not use active/shared test sandboxes.

### Hosted fixture substitution

[Workflow run 46483149365](https://github.com/rocker-code/m2t/actions/runs/46483149365) at `9a303b1ce269de2ba061346b214ac3eec61706fa` passed the reviewed-SHA gate and stopped at fixture checkout: GitHub did not serve the local Rancho #448 revision `58c7c64a286eebaeba04659d22f08fdb869414ca` (`upload-pack: not our ref`). It did not build images or run Magento.

The published replacement is the verified ancestor `4262823d4b9887d59a69fcae0de34fdaa92cf97c`, merge commit of [Rancho #478](https://github.com/rocker-code/rancho-das-figueiras-magento2/pull/478) on `main`. Git tree and blob comparison found no changes in `src/composer.json`, `src/composer.lock`, `docker/` (including `docker/db/dump.sql`), `src/app/etc/` (including `env.php.template` and `config.php`), or all of `src/dev/tests/` (including PHPUnit configs, the GraphQL install config and selected native tests). This establishes equivalence of the selected inputs, not of the entire application tree: #448 adds Rancho Club code, schema and indexer changes. Minimum native validation and the disposable legacy fixture both use the same published revision. The verified #59 bundle of the old revision (SHA-256 `695ad553d064363d87cbaaf2297dad23ee9d04dbf759d0cdc683c502cad8ad96`) remains historical evidence; the acceptance criteria and pending native proof are unchanged.

## Acceptance evidence

| Obligation | Focused proof |
| --- | --- |
| New Minimum, heap, platform and isolation | Verify both scopes render/run the dedicated service with no host ports, only the sandbox network and compatible mounts; check actual 128m and two CPUs, then a valid equal-heap override in a fresh scope. Stub non-amd64 server and obsolete overrides and assert no search pull/build, DB or service mutation. Verify compatible repeat, unit/exec search-free and no cross-sandbox search access. |
| Fresh Magento and #60 | Run `bin/m2t --worktree "$fixture" test --junit "$out/integration.xml" dev/tests/integration/testsuite/Magento/Elasticsearch/Controller/QuickSearchTest.php --filter testQuickSearchWithMinimumTermsToMatch` and focused `dev/tests/integration/testsuite/Magento/Elasticsearch/SearchAdapter/AdapterTest.php`. Run `bin/m2t --worktree "$fixture" graphql --adapter rancho --sandbox-id "$token" --junit "$out/graphql.xml" dev/tests/api-functional/testsuite/Magento/GraphQl/Catalog/ProductSearchTest.php --filter testSearch`, then repeat. Require filtering, relevance and equal-page-size cases without changing assertions; observe install, GraphQL dump/upgrade/reindex and continued #60 hygiene, with scheduled-only exporter untouched. |
| Legacy protection and lifecycle | On a disposable selection create actual legacy Full with the baseline CLI; observe exact image/container/mount and DB identity and its installed data. The Full control may be used for this purpose after the verified cold reindex failure documented below, provided dump import and upgrade completed and the DB is readable. Record the failure explicitly. Attempt candidate startup; verify recreation diagnostic and all state unchanged, including stopped legacy search. Run scoped down preview and confirm only that owned target; exercise explicit scoped teardown including reset's existing route, and recreate a normal Minimum selection. Compare neighboring scope/job IDs, data and access before/after. Check busy/ambiguous targets remain protected; do not operate on real rollout targets during tests. |
| Comparable memory smoke | Run the same short, deterministic OpenSearch workload on Linux amd64 with fresh isolated nodes: load the same catalog documents, verify search results, reindex and verify the same results again. Use pinned Full with the old 512m/default-CPU profile and packaged Minimum with 128m/two CPUs, matching their actual sandbox search settings. Use equal warm-up, sampling and workload; compare Docker working set and cgroup charge and record swap/events, OOM/restarts. This measures search profiles directly, not Magento or end-to-end latency. Keep the real Magento cold/warm results for Minimum and use #59 as historical Magento/load context; do not substitute the incomplete Full run for a comparable measurement. |
| Published image | After separate authorization, confirm exact immutable GHCR pair, digests/manifest and provenance, and show a clean read-only consumer installing the exact revision and running real search via installed CLI by that digest. Confirm runner alias promotion only after evidence. |

Record exact SHA, image IDs, fixture identity, selected non-skipped JUnit and real run results via `m2t runs show`, `m2t runs verify` and source fingerprint, without copying private logs into the repo. Keep normal scope/ownership safeguards for test teardown.

### Evidence already available

- At the old partial HEAD `a7e4206`, `ev-20261130T052347Z-dfce52bf` records a passing local CI-style run including Minimum image smoke, negative checksum, older Compose rendering and GraphQL baseline/digest helpers; `ev-20261130T052518Z-fc882fc7` records passing owned lifecycle fixtures. These are pre-revision regression baselines and must be reconciled/rerun after the runtime simplification.
- `ev-20261130T045341Z-984185fe` covers former adoption/switch behavior on `7afaecd`; it does not prove refusal under this contract. #59's native results and memory samples are research evidence; inspected records do not prove the new candidate's fresh native Magento and legacy-refusal paths or an official release pull.

### Revised evidence plan

[Run 46494384989](https://github.com/rocker-code/m2t/actions/runs/46494384989) proved Minimum fresh/warm integration and cold/warm GraphQL, including #60 hygiene. Its cold/warm GraphQL search charge peaks were 398118912/411029504 bytes, with no swap, OOM or restarts. [Run 46499521249](https://github.com/rocker-code/m2t/actions/runs/46499521249) isolated Full's failure to Magento targeted reindex after successful dump, upgrade and mode transition. Full is to be retired; this change does not qualify it for native Magento or alter its implementation. The approved adjustment keeps native Magento requirements for Minimum, uses the failed Full installation only to prove owner-scoped protection/recreation on real backing, and uses a paired OpenSearch-only workload for a direct memory comparison. Host/fixture/runner differences prevent treating #59 as that direct comparison. Task 3.1 remains pending execution of the outstanding proofs.

## Workflow follow-up

- Recheck #56/#57 before merge and preserve dedicated isolation. Use strict OpenSpec validation and run official Verify if the native profile is separately authorized and enabled.
- After Minimum is verified and available, inventory and retire all old Full M2T agent selections using the existing lifecycle and the design's rollout procedure. Record removed/retained targets, reasons and safe retry for active or unverifiable selections. Do not add a new cleaner or execute rollout during planning.
