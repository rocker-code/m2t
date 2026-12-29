# Tasks

## 1. Collect and evaluate results

- [x] 1.1 Verify the scanner digest and implement local scanning and report validation in a Python helper under `scripts/`. In `tests/installer/trivy_test.py` stub scanner processes and check explicit categories, local-only resolution, missing image, failed process, absent, malformed and mismatched reports. Assert three outcomes, target-specific errors, cleanup and failing exit.
- [x] 1.2 Implement ownership and compatibility decisions. Test identical dependencies in fixture lockfiles and images, compatible HIGH and CRITICAL fixes, unresolved versus proven incompatible fixes, lower, unknown, unrated and unfixed warnings. Verify independent blocks for synthetic secrets in each target, owned vulnerabilities and Dockerfile failures.
- [x] 1.3 Render the bounded English summary. Test clean, license-only, warning-only and mixed outcomes, counts, safe remediation and omitted details. Inject sentinel matches, excerpts and hostile metadata into reports and diagnostics and verify absence from stdout, stderr, summary and retained files even on failure.

## 2. Integrate contribution checks

- [x] 2.1 Append the guarded step to `runner-image.yml`. Extend `tests/installer/image_publication_test.py` to exercise fork and same-repository PRs, main push, tag and dispatch including main. Check existing build reuse, permissions, no uploads or publication, prior failure propagation, release-wide scanner exclusion and unchanged job dependencies. Run focused installer tests.
- [x] 2.2 Update `CONTRIBUTING.md` with `test`, coverage limits, private reproduction, review and escalation via `SECURITY.md`. Compare examples against policy tests and check links.

## 3. Remediate and prove current behavior

- [x] 3.1 Address DS-0026 in runner, test and SSH Dockerfiles and DS-0002 in the SSH fixture. Adapt `tests/live/git_workflow.py` for non-root operation. Verify real probes, rescan configuration and run the live SSH workflow with local runner and SSH fixture images, checking push, authentication and cleanup.
- [x] 3.2 Review fresh findings on all three targets. Correct owned issues, remove unnecessary dependencies and apply compatible security upgrades. Record supporting constraints, tests, mitigation and escalation for remaining risks. Verify affected runtime and distribution contracts; report unresolved blockers without bypassing the gate.

## 4. Qualify the combined Minimum correction

- [x] 4.1 Verify the Ubuntu, GHSA, OpenSearch and Maven evidence in the design. Revise the search Dockerfile, version and labels together, pin upstream Guava JRE and failureaccess checksums and update `docs/installation-global.md` with provenance and reproduction. Check installed package versions, prior coordinate preservation, recipe identity and installer/publication tests.
- [x] 4.2 Extend `tests/search-image-smoke.sh` and focused tests to verify every checksum failure independently, missing or ambiguous original JAR rejection, corrected JAR identities, module startup and unchanged runtime invariants. Rescan the final image to prove all three cited CVEs resolved.
- [x] 4.3 Obtain independent comparative evidence against `3.10.0-m2t.1` using the design's repeated performance and stability checks and fresh/reused Magento integration and GraphQL workloads. Record identities, measurements, compatibility and review verdict. Stop qualification for missing, inconclusive or adverse evidence.

### Independent qualification (coordinator, 2026-12-29)

The coordinator qualified the selected workloads. A: `3.10.0-m2t.1`, tree `5aa1b038b5eb403ff19059e54eb0df58d6476eb7`, image `f822122d5923` (861842216 bytes). B: `3.10.0-m2t.2`, tree `7ce219683848ce7b564138f95b276bda66a1d9b6`, image `0b82ccfe94f1` (886727814 bytes). Root layers matched each corresponding CI reference.

ABBA BAAB, fresh Linux amd64 nodes, cores 6–7, two CPUs, default 128 MiB heap, network disabled. Each trial refreshed six bulk updates of 2,000 products with stable IDs. All 50 searches per trial returned 2,000 products.

| Metric per trial | A | B |
| --- | --- | --- |
| Ready (s) | 12.46 / 20.54 / 16.07 / 11.97 | 8.40 / 7.40 / 20.86 / 31.45 |
| Warm median ms per 2,000 updates | 67 / 111 / 130 / 91 | 78 / 94 / 104 / 126 |
| Search p95 (ms) | 6 / 6 / 5 / 7 | 7 / 5 / 7 / 4 |
| Cgroup peak (MB) | 442 / 479 / 497 / 409 | 456 / 398 / 484 / 450 |

No errors, restarts, OOMs or consistent regression. Shared-host noise included B's 31.45 s outlier; four earlier cold starts each ranged from 7.16–12.62 s (A) and 8.04–16.40 s (B). These timings provide no latency guarantee.

Public fixture `a6e951db0f1751601f398156a5e264cf63aeb743`, runner `dd098476fe0d`. Eight integrity-verified passes, one unchanged test and two assertions per run. Each pair lists fresh then reused:

| Workload | A | B |
| --- | --- | --- |
| GraphQL `ProductSearchTest::testSearchWithFilterWithPageSizeEqualTotalCount` | `run-20261229T161433Z-5e5e1206`, `run-20261229T162400Z-d4c8fd7c` | `run-20261229T162523Z-89ef170c`, `run-20261229T162756Z-de74fc2b` |
| Integration CatalogSearch Fulltext Model Plugin `CategoryTest` (reindexAll and category deletion invalidation) | `run-20261229T164418Z-d0331b13`, `run-20261229T164744Z-0353e326` | `run-20261229T164418Z-8db3ee6a`, `run-20261229T164741Z-7d762fe8` |

Both integration fixtures initially failed. Disposable fixtures relocated `app/code/Magento` to `app/code/Core` with matching autoload changes for the reserved testmodules mount. They enabled Magento's `TestSetupDeclarationModule1` registration, module.xml and InstallSchema to exercise legacy `setup_module` for integration attestation.

Wider coverage remains limited: GraphQL `testSearch` had the same Luma count failures on both recipes (8 vs 7, 87 vs 3). Standalone `FulltextTest::testReindexAll` reported 8 vs 5 on B; paired diagnosis pending. Disclose these results in review. No full Magento suite claim.

## 5. Verify integrated validation

- [x] 5.1 Check discovery, fixture isolation, checkout mounts, tool versions and disk space. Run existing validation including installer discovery, `tests/run.sh`, runner and search smoke checks, checksum failure and Compose checks. Run the actual helper against those builds and inspect sanitized results and exit status.

## Local validation and residual risk

- Linux amd64, Docker 29.10.2, Python 3.14.8, PHP 8.4.29, Bats 1.14.0. The test image used the issue checkout mounted read-only at `/code`; installer stubs and SSH used temporary homes. Search smoke used a fresh disposable volume and isolated network. The recipe tree `7ce219683848ce7b564138f95b276bda66a1d9b6` must be committed for the distribution fixture's `HEAD` check. All 27 distribution and 48 publication tests passed. Bats passed 523 tests. Runner and search smoke, Compose, live SSH push, ShellCheck, benchmark and site tests passed.
- `tests/search-image-smoke.sh` rejected each of three bad checksums and both missing and duplicate originals for each JAR. Candidate `e144016a0f99` and CI build `38e55f56335b` had identical Docker configuration and root filesystem layers. Both loaded `transport-grpc`, retained the JVM defaults and stopped gracefully. Ubuntu glibc packages were `2.39-0ubuntu8.14`, login and passwd `1:4.13+dfsg1-4ubuntu3.4`. Maven Central and its Google mirror agreed on both SHA-256 pins. [Guava 33.7.2](https://github.com/google/guava/releases/tag/v33.7.2) documents the JRE fix; the updated pair follows [OpenSearch's merged change](https://github.com/opensearch-project/OpenSearch/commit/47b51a6ef038693a9cf6b62f7957e0b7c7c72cdf).
- Trivy 0.77.0, 2026-12-29: the Java database exceeded the local `/tmp` quota; a fresh disk-backed cache allowed all three scans to finish. No blockers or operational errors remained. Checkout: four license findings. Search: 49 medium and five low warnings, 958 license findings, none of the three targeted CVEs. Keep the node private to the sandbox, restrict test inputs and recheck supported Minimum revisions; arbitrary module upgrades require separate compatibility proof.
- Runner: 831 dependency warnings, 1,081 license findings. All 144 HIGH/CRITICAL occurrences had no reported fix (104 affected, 38 deferred, two will not fix). Kerberos libraries accounted for 68; SQLite, XML, SSH, Git, curl and MariaDB also contribute. PHP extensions and Git/database workflows depend on these tools and libraries. Keep Bookworm security upgrades enabled, run as the unprivileged user, restrict remote access to trusted hosts and isolate untrusted fixtures from secrets. These controls do not eliminate exposure to malicious inputs. Review the five critical advisories (CVE-2023-6879, CVE-2025-7458, CVE-2026-6653, CVE-2026-60002, CVE-2023-45853) before merge; escalate unacceptable exposure privately and evaluate a supported base replacement if patches remain unavailable. Counts are observations only.

## Workflow follow-up

- The coordinator reviewed the five critical Bookworm advisories covering image codecs, SQLite, XML, SSH rekeying and minizip. Restrict use to isolated tests with trusted inputs and remotes. Do not use these images in production.

- Verify hosted PR and main results when available, including fork behavior, resource cost and summary safety. Record unavailable events as pending. Never trigger publication to test exclusions.
