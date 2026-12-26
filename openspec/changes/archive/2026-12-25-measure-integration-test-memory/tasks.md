# Tasks

## 1. Opt-in and scope

- [x] 1.1 Add direct-run flag parsing, batch rejection and launch-scoped activation. Update CLI help and daily-use documentation with the command, private log lookup by run ID and the allocation metric's limitations. Prove the option is off by default, is consumed only before `--`, is rejected for manifest/resume, and preserves PHPUnit arguments and existing #68 behavior in the CLI tests below.

## 2. Sampling and reporting

- [x] 2.1 Add fail-open PHPUnit event sampling through the existing prepend path, with per-occurrence pairing. Extend the locked live runner fixture to prove real ordinary and isolated sampling, unavailable samples, preserved reports/native progress and preserved statuses.
- [x] 2.2 Persist observations via private host log capture and append the bounded ranking during finalization. Extend CLI tests to prove correct ordering, incomplete/unavailable handling, current-run attribution, and retention and status after a catchable interruption.

## 3. Integrated verification

- [x] 3.1 Run the focused CLI and real runner checks below on the built candidate, including the existing live-progress and run-level memory checks. Run the broad Bats gate and note actual evidence IDs/results.

## Verification matrix

| ID | Issue criterion / concrete risk | Implementation surface | Focused proof | Evidence |
|---|---|---|---|---|
| A1 | Explicit activation, off by default; shared batch entry point cannot activate accidentally | `skills/m2t-integration-tests/scripts/lib/{cli,cmd_test,cmd_batch}.sh`, `runner/bin/m2t-run` | Extend `tests/cli/{help,groups,progress}.bats`: direct opt-in, bare default, batch manifest and resume rejection, passthrough after `--`, and one runner launch with existing observer still enabled. | `ev-20261226T025551Z-7b4478f5` passed |
| A2 | Same-process before/after and signed delta per native ID, including data sets; unknown samples excluded | `runner/bin/{m2t-run,m2t-install-config}`, preserving `runner/php/m2t-live-progress.php` with the separate `m2t-test-memory.php` tracer | Extend the PHPUnit 10.5.66 fixture and `tests/live/php-memory.sh` or its companion: retained allocations in the parent and a real `RunInSeparateProcess` test; prove distinct PIDs and assert each delta against process-local allocator evidence, not just the presence of a row. Include a named dataset and a child process which cannot return a complete event pair. | `ev-20261226T024719Z-4e961238` passed, including aborted child unavailable |
| A3 | Ranking and partial evidence genuinely live on host | `skills/m2t-integration-tests/scripts/lib/{cmd_test,run_registry}.sh` and private log summarizer | Extend the CLI command/log fixtures in `tests/cli/progress.bats`. Prove bounded descending positive rank, preservation of non-ranking raw values, incomplete/torn/stale sample handling, and log readability by run ID after interrupt without reading container tmpfs. Make the test observe a record on the host before it signals the command; assert exit 130 and the partial ranking. | `ev-20261226T025551Z-7b4478f5` passed: status 130, private host ranking retained |
| A4 | Preserve status, reports, native live progress, isolation, and the #68 diagnostic | Shared CLI/registry and runner paths above | Reuse `tests/cli/{progress,timings,run-registry}.bats`, `tests/runner/live-progress.bats`, and real `tests/live/{live-progress,php-memory}.sh`. Compare opt-in versus default for pass, assertion failure, isolated child failure and fatal OOM where applicable; verify JUnit semantics and timing schema/status (not byte-identical durations), no native output loss, and a passing suite with observation missing/unsupported. | `ev-20261226T024719Z-4e961238`, `ev-20261226T024719Z-853cb1c7`, `ev-20261226T025452Z-63c7ce88` passed |

Pre-archive `tests/run.sh`: 521 passed, 0 skipped (`ev-20261226T024951Z-e4abd9f0`).
The six issue-specific CLI checks passed again after placing the summarizer in
the existing packaged registry library (`ev-20261226T025551Z-7b4478f5`). The
exact clean-HEAD gate is recorded separately after archive and commit.

## Test preflight and gates

- **Selection:** Start with `tests/run.sh tests/cli/help.bats tests/cli/groups.bats tests/cli/progress.bats tests/cli/run-registry.bats tests/cli/timings.bats tests/runner/live-progress.bats`. `tests/run.sh` builds images from its own checkout and mounts that checkout at `/code:ro`. Direct integration, batch and GraphQL share the run registry; GraphQL also uses the progress payload (`runner/bin/m2t-graphql`). Unit/exec use separate `output_capture.sh`; no feature toggle or fixture change is needed there. No changed Magento defaults or consumer fixture bindings.
- **Real runner:** Run the relevant `tests/live/` scripts against the freshly built candidate image (`tests/live/php-memory.sh m2t-runner:dev`, `tests/live/live-progress.sh m2t-runner:dev`, and a companion if used). The existing PHP memory fixture mounts `tests/fixtures/phpunit10` read-only and copies the Composer manifest/lock into a disposable `/app/src`; it stubs database provisioning/application phases only. Assert the actual PHP runtime, installed version and fixture test discovery/filters before relying on evidence. Use the candidate's mounted sources and distinct IDs/nonces; container removal owns rollback. No live Magento database, worktree vendor writes or shared sandbox are needed for those runner fixtures.
- **Observed in planning:** All named baseline test/fixture files are tracked. Docker daemon responds and a local `m2t-runner:dev` exists, but that tag is not proof of a candidate build. `preflight-check lock --root tests/fixtures/phpunit10` reports host `vendor/composer/installed.json` not installed, consistent with the fixture installing inside the container. Before the live proof, verify successful in-container Composer install, executable/lock parity (PHPUnit 10.5.66) and actual selection. Avoid concurrent retagging of `m2t-runner:dev` while these checks run, or use the candidate image ID for live scripts. No behavioral tests were run during planning.
- **Full local gate:** `tests/run.sh` without arguments runs all CLI and runner Bats suites. Re-run it on exact final clean HEAD after archive/changelog, with verified local evidence per the workflow. Retain the focused real PHPUnit proof separately; the Bats suite does not replace it.
- **CI gate:** `.github/workflows/runner-image.yml` job `test` runs on PR and includes ShellCheck, installer/benchmark tests, broad `tests/run.sh`, image smoke and Compose render checks. The existing standalone real PHPUnit scripts are linted there but not executed by the job. The #68 PR showed `runner-image / test` success; no required-check mapping was exposed by the queried main branch rules/protection endpoints. Recheck actual candidate SHA and live GitHub policy at delivery.
