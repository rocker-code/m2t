# Tasks

## 1. CLI identity and compatibility

- [x] 1.1 Add `m2t graphql` dispatch and reuse existing path/config/PHPUnit-option parsing and report-path validation, with functional config selection and zero-test rejection; prove `tests/cli` and `tests/runner` cover selected file/directory, filter and bad paths, while `m2t test --help`/existing tests remain unchanged.
- [x] 1.2 Add validated optional `--sandbox-id` for GraphQL and derive labeled collision-resistant job instance names from path plus token; prove Bats tests for same path/different jobs, repeated identity, invalid tokens and `--no-wait` contention.
- [x] 1.3 Document command/identity/exit behavior in README and `skills/m2t-integration-tests/SKILL.md`; verify CLI help/examples agree with actual parser and old integration instructions still apply.

## 2. Isolated HTTP topology and source freshness

- [x] 2.1 Extend runner image and Compose topology for isolated functional HTTP, DB, search, AMQP, Valkey and volumes with no host ports; prove Compose config/image-smoke and live health tests, and that starting GraphQL does not restart or reuse integration DB/tmpfs.
- [ ] 2.2 Serialize the functional synchronization and HTTP lifecycle under the selected instance lock, sharing fresh source/vendor/config with PHPUnit and quiescing HTTP before rsync; prove focused test and live edit showing both processes see new code, with original worktree metadata unchanged.
- [x] 2.3 Implement bounded valid GraphQL JSON probe with diagnostic service/HTTP logs and failure code distinct from PHPUnit; prove valid operation, unavailable server and invalid payload cases with runner tests plus a live endpoint sample.
- [x] 2.4 Document network alias, readiness and troubleshooting for local agents; verify the documented command needs no host port, hosts edit, host PHP or host Composer.

## 3. First-run preparation and state validation

- [ ] 3.1 Implement a versioned, explicit adapter/config contract and Rancho adapter reading only its committed dump/template/functional PHPUnit config and test-only crypt key; validate inputs and sandbox-only service endpoints before using them, and prove missing/unresolved/unsafe inputs fail without writing to host source or leaking Composer auth.
- [x] 3.2 Automate first-run DB import, env/config generation, config import, setup upgrade, DI compile and reindex, then healthy HTTP; prove real `PointsExclusiveAddToCartTest` through an image locally built from this PR's exact runner Dockerfile (or ephemeral SHA-pinned candidate image) on a fresh Rancho sandbox with positive JUnit count, no manual setup and phase-specific failure reports. Published-image consumer proof is a separate post-merge delivery gate.
- [ ] 3.3 Implement atomic phase metadata and integrity checks for image/vendor, adapter/dump/template, module/schema/patch/config/DI inputs and actual DB presence; prove focused tests for unchanged reuse, incomplete marker, missing tmpfs tables and incompatible input.
- [ ] 3.4 Implement safe classification and minimum correct update/rebuild for source-only, test-only, dependency, setup/patch, config and DI changes, with HTTP/cache/OPcache invalidation; prove Bats classification and live representative code and installation-input edits, log each invalidation reason.
- [x] 3.5 Document adapter requirements, invalidation decisions and recovery/reset steps; verify first/repeat user commands and check that no production/development config is copied into the instance.

## 4. Hygiene and recovery

- [x] 4.1 Capture and validate a clean-installed baseline before tests; add adapter-backed clean-state proof covering fixture rollback and HTTP-persisted mutations plus isolated DB/Valkey/index/cache state, mark RUNNING/dirty until verified or restore baseline, and prove two successive real Club GraphQL runs without duplicate fixtures or persisted cart leakage.
- [ ] 4.2 On interrupted test, failed rollback, partial setup or lost database, quarantine state, perform at most one bounded safe recovery, and return actionable phase/reset diagnostics if it fails; prove fault-injection and live DB tmpfs restart scenarios without a false READY marker.
- [x] 4.3 Document hygiene limitations for other adapters and why `TESTS_CLEANUP` does not imply complete rollback; verify that unsupported cleanup cannot silently mark a reusable installation.

## 5. Lifecycle and CI job evidence

- [ ] 5.1 Extend status/reset/down/gc to discover scoped functional resources by labels, preserve integration reset default and shared vendor, and skip locked/other-job resources; prove existing lifecycle Bats plus two-worktree/same-path job Docker examples.
- [x] 5.2 Export available JUnit, logs and phase TSV on success/failure before job cleanup without replacing primary exit code; prove tests for PHPUnit failure, setup failure, empty discovery and partial reports.
- [ ] 5.3 Add a reproducible GitHub Actions consumer example with job-unique identity and explicit image input: exact-head Dockerfile-built candidate (or ephemeral SHA-pinned image) before merge, immutable published digest after merge, with `if: always()` diagnostics/artifact upload followed by scoped cleanup on success/failure/cancellation where supported, plus abrupt-loss gc guidance; validate workflow syntax and exercise controlled success/failure/cancel paths without modifying Rancho CI.
- [ ] 5.4 Verify disposable no-cache run and compatible-cache persistent run on equivalent selected Rancho tests using the exact-head candidate image before merge; record app SHA/image ID/resources, test count/results, phase timings, cold/hit state, runner-minutes and cleanup outcome; do not mistake these runs for published-image proof or claim a speed guarantee on incomplete measurements.

## 6. Final cross-boundary verification

- [ ] 6.1 Execute `tests/run.sh`, image smoke, applicable focused live tests, integration before/after GraphQL, two isolated worktrees and same-checkout job identity under available sandbox resources; record exact commands, SHAs, pass/fail, JUnit counts and initial/repeated timings or explicit environment blocker.
- [ ] 6.2 Inspect final requirement/scenario → implementation → test map against T1–T11, preserved integration and CI obligations; run official OpenSpec implementation verification if supported and `openspec validate graphql-functional-sandbox-per-worktree --strict`, documenting residual limitations and the pending post-merge published-image delivery gate before PR.

## Local execution evidence (2026-11-01, incomplete change)

- Rancho SHA `48a85a6d1a4de6efc1a3af850d68eb39c25f0974`; local candidate image ID `sha256:da7150d7638e63e08e62d0c3eb40c876da9499541a7df9fa85ebee7ce61c0011`, built from the issue checkout's `runner/Dockerfile` and current uncommitted runner scripts. This is **not** the published image. Logs, JUnit and phase TSV files are preserved under `/tmp/opencode/issue9-*` on the test host.
- Fresh `PointsExclusiveAddToCartTest.php`: exit 0, JUnit 1 test / 4 assertions / 0 failures, 536.150s selected phase sum (`issue9-graphql-pass.tsv`; vendor 357.857s, preparation 132.209s, PHPUnit command 21.360s including hygiene). Same-instance repeat: exit 0, same count, 38.586s (`issue9-graphql-warm.tsv`; preparation 3.146s, no source dump/DI compile/full reindex). Both runs restored an installed baseline after HTTP mutations and ended READY.
- Empty `--filter M2T_NO_SUCH_TEST`: exit 64, JUnit `<testsuites/>`, with baseline recovery (`issue9-graphql-zero.tsv`). Restarted only the functional MariaDB tmpfs: next run detected zero tables, rebuilt and passed 1/4 (`issue9-graphql-recovery.tsv`).
- Integration `PointsExclusiveQuoteTest.php` before and after a further positive GraphQL run: exit 0, 14 tests / 79 assertions each (`issue9-integration-before.*`, `issue9-integration-after.*`). A second detached Rancho worktree at the same SHA used a distinct labeled functional instance and passed 1/4 (`issue9-second.*`). A temporary message change in both the second worktree's HTTP PHP plugin and test was observed in a passing 1/4 run without reinstall (`issue9-freshness.*`); a temporary no-op `di.xml` edit caused a logged input invalidation/full rebuild and passed 1/4 (`issue9-di.*`). Both edits were undone; both Rancho test worktrees were clean afterward.
- Final local checks: `tests/run.sh` (80 Bats), image smoke, GraphQL probe and search-digest smoke, Compose config, `openspec validate graphql-functional-sandbox-per-worktree --strict`, and `git diff --check` passed. No hosted CI candidate run, controlled cancellation, same-path *live* dual-job run, or published-image digest consumer has been proven; unchecked tasks remain unchecked. Do not archive or claim delivery.

## Workflow follow-up

- Archive and sync validated delta on this feature branch only after implementation and required checks; inspect archived and main specs in the same eventual PR.
- After reviewed merge, use the existing `runner-image.yml` publication on `main` or the established version-tag path; verify its success and record the merged implementation SHA and immutable GHCR image digest. The user authorized publishing a functional image, but this does not authorize publishing an unreviewed PR image as `main`.
- Run the documented CI consumer with `M2T_RUNNER_IMAGE` set to that published digest and a pinned Rancho SHA; capture real GraphQL JUnit count/result, host logs and phase measurements. Call #9 **delivered only after** this gate passes; on publication or consumer failure, report delivery blocked and route a fix through normal review. Pre-merge candidate-image success is insufficient.
- Incorporate the owner's separate request for current `my-ai-skills` configuration only in the authorized later delivery phase, after inspecting the main checkout's untracked files and without copying or overwriting them during this planning commit.
