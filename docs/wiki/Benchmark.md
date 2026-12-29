# Benchmark

Run **Actions → M2T benchmark → Run workflow** manually. The [workflow](https://github.com/rocker-code/m2t/blob/main/.github/workflows/benchmark.yml) needs repository variable `M2T_BENCHMARK_REPOSITORY` (`owner/repository`), `M2T_BENCHMARK_TOKEN` with read-only fixture access for checkout without persisted credentials, and `COMPOSER_AUTH` prepared privately as `$HOME/.composer/auth.json`. It leaves the fixture project's pipeline unchanged.

## Current guard

The [versioned policy](https://github.com/rocker-code/m2t/blob/main/tests/benchmark/budget.json) requires `fixture_ref` resolving to `ef8cdede65028640094c534202baf8d237681074`, `opcache_cli=1`, the fixed scenario digest and configured runner `ubuntu-24.04`. Another fixture SHA or `0` is incompatible with this policy. The 35-minute job timeout is separate. The two read tests in `tests/benchmark/EnvironmentTest.php` query installed modules and resolve application configuration.

1. First execution prepares the instance, image, dependencies, services, snapshot and PHPUnit. Existing caches may reduce preparation.
2. Repeat uses the same selection and compatible resources with refreshed code. Project `TESTS_CLEANUP` still applies and can trigger reinstallation.

Require valid evidence for both runs, including test counts and no skips. Only `repeat.phpunit.seconds` is compared: **30 seconds inclusive**. Above that is `performance_regression`. The [historical reference](https://github.com/rocker-code/m2t/blob/main/docs/benchmark/issue-1-performance-budget.md) measured 19.170, 22.565 and 21.249 seconds. Those observations informed the operational margin.

The summary compares wall time, image, vendor, lock wait, services, snapshot, platform, database, installation config and PHPUnit. The benchmark wrapper measures original bootstrap including cleanup, installation when needed and initialization. JUnit supplies case durations. Both are inside PHPUnit total; never add them to it. Reports include exits, tests, failures, skips, cleanup, OPcache and budget outcome, reason, measured time, limit, signed difference, policy and available configuration. Artifacts retained 30 days include TSV, JUnit, logs, runs, metadata, budget JSON and summary. Available image, PHP, CPU, RAM and container observations aid diagnosis. Snapshots do not measure peak memory.

## CLI OPcache

The runner enables CLI OPcache by default (256 MB, comments retained, timestamp validation, `revalidate_freq=0`, 2-second file update protection, JIT off). Mutable `/**/etc/env.php` and `/**/etc/config.php` are excluded. Do not assume bytecode persists across CLI processes. The benchmark validates the requested mode inside PHPUnit after bootstrap. For local diagnosis outside the guard:

```sh
M2T_OPCACHE_CLI=0 m2t test app/code/Vendor/Module/Test/Integration
m2t test --timings /tmp/m2t-phases.tsv --junit /tmp/m2t-tests.xml app/code/Vendor/Module/Test/Integration
```

The [early comparison](https://github.com/rocker-code/m2t/actions/runs/40447989793) on `dd557d509e3059b342bc74ec3ef4d8c69f638d5d` without OPcache recorded bootstrap 29.912 / 31.728 s and PHPUnit 32.486 / 34.061 s (first / repeat). Build and vendor affect cold totals. Compare matched revisions and repeated samples for mode experiments; this historical workload is outside the current guard.

## Local timing

Host Python 3 and Composer access are required for vendor operations. TSV (`phase`, `seconds`, `exit_code`) can be partial after preparation failure. `runner_wall` overlaps internal phases. Local PHPUnit total lacks the benchmark bootstrap breakdown. Timing flags preserve isolation, cleanup, arguments and native status.

Civil time can jump. Host and runner truncate full `date %N` nanoseconds to milliseconds including fractional zeros on uutils 0.12. Negative intervals remain signed. Unreadable clocks produce `invalid` and generic warnings; both cases fail benchmark validation. `duration unavailable` leaves functional results intact. UTC retains `.mmmZ`; see [run and batch evidence](https://github.com/rocker-code/m2t/wiki/Run-history) for clock failures.

For P01 and P03 in [Engineering Principles](https://github.com/rocker-code/m2t/wiki/Engineering-Principles), report end-to-end time separately from the repeat PHPUnit budget. Record cache state and invalid attempts before comparing equivalent runs.
