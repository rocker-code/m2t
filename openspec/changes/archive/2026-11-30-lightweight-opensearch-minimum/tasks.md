# Tasks

## 1. Keep verified packaging and distribution

- [x] 1.1 Retain the Minimum recipe, installer pairing and tag release gates; remove stale Full/profile directions and stale transitional CI inputs. Revalidate image smoke and bad checksum, installer and publication tests. Confirm the authorization, exact-revision read-only installed-consumer proof, license/security and provenance checks, and no alias promotion without proof; the actual publication is a separate release step.

## 2. Reduce runtime to one Minimum path

- [x] 2.1 Simplify the resolver, Compose paths and grouped-test evidence to Minimum only. Reject unsupported Docker server platform and nonempty legacy image/profile settings early with actionable diagnostics; keep heap validation/override. Verify both rendered scopes, bad inputs, effective batch identity and search-free unit/exec using existing tests.
- [x] 2.2 Remove in-place profile/adoption logic, transition records and runner/SQL/reindex helpers/tests listed in the design. Keep only the read-only selected-scope guard and existing startup/readiness/lifecycle wiring. Test that wrong image/backing, absent search with unproven legacy state, activity and foreign ownership stop before service or DB mutation. Verify #60 phase/hygiene and preexisting SQL/integration guards remain intact.
- [x] 2.3 Update `docs/README.quickstart.md`, global installation and existing skill/CLI guidance: one distribution, heap, architecture/plugin limitations, exact scoped preview/retirement/recreation and non-automatic cleanup. Verify documented commands and that the startup guard does not gate `down`/`reset`.

## 3. Validate the supported Minimum path

- [x] 3.1 Verify Minimum on native Magento integration and GraphQL: fresh integration install, warm adapter test, cold GraphQL fixture setup/upgrade and targeted reindex, and warm GraphQL reuse with #60 hygiene. Preserve the exact hosted run and JUnit provenance below.
- [x] 3.2 Run the final repository checks: ShellCheck, installer and benchmark Python suites, Bats, runner and Minimum image smoke, benchmark PHP syntax and Compose render; include existing GraphQL baseline/search-digest and scoped lifecycle regressions.

## Minimum evidence

Both hosted runs used Linux amd64, Docker 28.0.4, Compose 5.0.2 and the published consumer Magento 2.4.8-p4 fixture at `4262823d4b9887d59a69fcae0de34fdaa92cf97c`. The fixture source fingerprint was `sha256:6b27e16f6a18cfb8bb3b857fb9a8ed41e5d50e321ad9742349d91dc86b23b23d`. Each run logged successful selected-run verification and non-skipped JUnit with zero errors or failures: fresh integration `QuickSearchTest::testQuickSearchWithMinimumTermsToMatch` and warm `SearchAdapter/AdapterTest::testMatchQuery` (1 test / 2 assertions each); cold and warm GraphQL `ProductSearchTest.php --filter testSearch` (3 tests / 54 assertions each): `testSearchAndFilterByCustomAttribute`, `testSearchAndSortByRelevance`, and `testSearchWithFilterWithPageSizeEqualTotalCount`.

| Hosted run | Exact M2T commit | Minimum run IDs (integration fresh/warm; GraphQL cold/warm) |
| --- | --- | --- |
| [46494384989](https://github.com/rocker-code/m2t/actions/runs/46494384989) | `98943cc2e53df68b7f68f7a7b5fc6f31205382f1` | `run-20261130T193132Z-b69b21e8`, `run-20261130T193406Z-538b5d11`; `run-20261130T193613Z-5cd18a54`, `run-20261130T194036Z-4e5b00f7` |
| [46502553377](https://github.com/rocker-code/m2t/actions/runs/46502553377) | `d6d1eae3242e10da4a1f5e25f570e4eb313b288a` | `run-20261130T201639Z-e4c484a8`, `run-20261130T201918Z-dbdbe3b8`; `run-20261130T202132Z-f93c1d17`, `run-20261130T202613Z-3e9f0661` |

The linked logs contain the per-run JUnit hashes and exact runner/search image IDs. Both workflow runs had an overall failure after passing these Minimum stages. For Minimum's native catalog GraphQL workload, the cold/warm peak cgroup charges were 398,118,912 / 411,029,504 bytes in run 46494384989 and 417,333,248 / 422,027,264 bytes in run 46502553377. Neither run reported swap, OOM events, OOM kills or restarts. These are workload-specific measurements. The runtime sources, runner, Compose and search recipe are unchanged from both commits. No Full validation or baseline comparison was run for this scope revision.

Legacy and ambiguous selections are still covered by the existing read-only guard and scoped lifecycle regression fixtures. Production retirement is separate from acceptance and requires separate authorization. The tag-only immutable GHCR publication, exact-revision installed CLI proof and alias promotion gate remain separate release checks; the hosted Minimum evidence is not release proof.

## Final local checks

- ShellCheck and distribution shell syntax; 42 installer and 18 benchmark Python tests; 415 Bats cases using a candidate-built runner and test image.
- Runner image smoke, benchmark PHP syntax, Compose render of both isolated search scopes, GraphQL search digest, and the isolated MariaDB lifecycle fixture (seven checks).
- Minimum image smoke: non-root OpenSearch 3.10.0 with equal 128 MiB heap and two effective CPUs, graceful stop, and rejection of a bad upstream checksum. An isolated Minimum container was also healthy with equal 192 MiB heap.
- Verified the pinned Compose 5.0.2 download against its checksum and version in an isolated Docker config. The official installed-consumer test remains part of the separately authorized release.

## Workflow follow-up

- Recheck #56/#57 before merge and preserve dedicated isolation.
- Official Verify: not run. This checkout uses OpenSpec 2.2.0 with the `core` profile, which has no generated Verify skill or `verify` CLI command. Enabling the workflow would require a profile change and regeneration outside this issue.
