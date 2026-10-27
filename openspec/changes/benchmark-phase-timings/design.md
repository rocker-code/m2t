## Context
The host orchestrates image/vendor preparation, lock acquisition, services and snapshot synchronization. The runner then checks the platform, provisions the database, writes install configuration and starts PHPUnit. Rancho currently requests TESTS_CLEANUP=enabled.

## Decisions
- Opt-in `--timings` produces TSV without adding host runtime dependencies. Instrument sequential boundaries without wrapping commands in conditionals, preserving Bash errexit and PHPUnit exit codes. Partial setup failures retain completed phases.
- A workflow dispatched manually uses a read-only database/application scenario with two fixed tests. A benchmark-only XML copy wraps the original bootstrap; source configuration and cleanup semantics remain unchanged.
- Record first and repeated executions on the same instance, including image/vendor costs in the first. Bootstrap time includes cleanup/install/init rather than claiming exact installation timing. JUnit reports case time; nested durations are explicitly non-additive.
- Use hosted Ubuntu and record actual SHAs/image IDs/CPU/RAM/PHP/tmpfs. Memory snapshots are not peak measurements. No fixed time limits until a baseline exists.
- Private application checkout needs M2T_BENCHMARK_TOKEN, and Composer needs COMPOSER_AUTH. No secret values enter benchmark metadata. Run only via workflow_dispatch, not untrusted pull requests.
- Publish partial reports even on failure, and always remove the test instance. Functional failures, skipped/missing cases and invalid measurement reports remain failures.

## Validation
Unit tests for report accounting and preserving bootstrap/cleanup, Bats timing tests, ShellCheck and shell syntax checks. Existing runner smoke/Bats remain in CI. Actual Docker/Magento execution needs a Docker-capable runner and repository secrets.
