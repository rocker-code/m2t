# Resources and measurements

Historical README `41f4fee`, before Minimum: Magento 2.4.8-p4 fixture, OpenSearch Full, Linux with 4 cores and 16 GB.

| Item | Observation |
| --- | --- |
| Idle instance | About 1.4–1.6 GB (OpenSearch 1.0 GB, MariaDB 0.3–0.4 GB, RabbitMQ 0.12–0.14 GB, runner 10–30 MB) |
| Focused PHP run | 0.2–0.5 GB |
| Full suite in one PHP process | About 2.1 GB; integration defaults to a 4G limit |
| Startup with local images | About 55 s |
| Vendor build with download cache | About 3 min; 655 MB on disk |
| First run in a fresh worktree | 5–7 min including image, vendor, services, sandbox and tests |
| Second focused run (2 tests) | About 1 min 45 s with reused containers, no build or startup |
| Snapshot refresh | About 2 s initially, under 1 s afterwards |

In [#59](https://github.com/rocker-code/m2t/issues/59), 10,000 products and two concurrent runs gave peak cgroup memory of 456.7 MiB on Minimum versus 2369.3 MiB on Full. Concurrent p95 was 117.6 ms versus 97.1 ms. The baseline grew during the experiment. These observations cannot certify other workloads, suites or platforms.

Minimum defaults to 128 MiB heap and two CPUs. Set `M2T_SEARCH_HEAP` for a new selection only. Account for shared MariaDB once and measure actual concurrency before sizing. The [benchmark](https://github.com/rocker-code/m2t/wiki/Benchmark) uses a distinct repeat PHPUnit time budget.

For P08 in [Engineering Principles](https://github.com/rocker-code/m2t/wiki/Engineering-Principles), separate shared resources from the additional cost of each workload. Identify unavailable measurements.
