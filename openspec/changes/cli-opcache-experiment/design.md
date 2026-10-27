## Context
The initial benchmark ran two fixed read-only tests with TESTS_CLEANUP=enabled on Blacksmith. OPcache was loaded but opcache.enable_cli=0. Warm total was 36.632 seconds, including 31.728 seconds of cleanup/install/init.

## Decisions
- M2T_OPCACHE_CLI defaults to 0 locally, accepts only 0 or 1 before touching Docker, and is forwarded to the runner via Compose. PHP INI reads the container environment, so child PHP commands during installation see the same mode.
- Explicitly ensure OPcache in the image. Use 256 MB, retain comments and timestamp validation (revalidate_freq=0, file_update_protection=0), disable JIT. Source snapshots/generated code must be checked for changes. Do not persist a file cache or promise cross-command CLI caching.
- Add a manual workflow choice, defaulting to 1 for this experiment. Keep both first/repeated runs and preserve TESTS_CLEANUP.
- Record active OPcache state from the measured PHPUnit bootstrap and reject a mismatch. Report effective settings and document the distinction between cold total setup and bootstrap/PHPUnit durations.
- For comparison use the baseline fixture SHA dd557d509e3059b342bc74ec3ef4d8c69f638d5d and preferably run 0 and 1 on the same new M2T revision. No performance failure threshold is introduced.

## Validation
CLI invalid-value regression, report mode verification, existing test suites and Docker image smoke checks for default-off/opt-in-active/comment preservation/timestamp checks/JIT disabled. Full Docker/Magento measurement is performed manually after merge; do not claim a measured gain before results exist.

## Follow-up: mutable deployment configuration
Run 40449692071 failed in setup:install with `Connection "default" is not defined`, before tests. An identified risk is caching deployment configuration rewritten in the same second: Magento's Writer uses non-forced opcache_invalidate, while Reader includes the PHP configuration. The experiment had also set file_update_protection=0.

Restore PHP's two-second protection and blacklist `/**/etc/env.php` and `/**/etc/config.php` so installer/sandbox configuration is always read from disk. Keep application code cacheable. Add a real-OPcache smoke regression: prove a stable control file is cached, then rewrite deployment config with identical size/mtime and verify fresh reads. This removes the identified stale-configuration risk; confirmation of the installation failure requires a fresh Magento benchmark.

The first smoke regression caught incorrect blacklist patterns: PHP resolves relative entries against the blacklist file directory and a single wildcard does not cross directory separators. Use absolute `/**/etc/env.php` and `/**/etc/config.php`, as confirmed against PHP 8.4 zend_accelerator_blacklist.c. Keep the real-OPcache regression as the acceptance check.

## Default activation and publication
After successful Magento benchmarks 40451116010 (CLI OPcache=1) and 40451699868 (CLI OPcache=0) on the same M2T revision, application SHA and image, the user requested publication with OPcache active. Default the image, Compose and benchmark fallback to 1, preserve explicit 0 opt-out, and smoke-test the default active process plus opt-out and mutable deployment-config regression. Publish the main image only after CI succeeds. Previous experiment decisions above describe the initial opt-in rollout.
