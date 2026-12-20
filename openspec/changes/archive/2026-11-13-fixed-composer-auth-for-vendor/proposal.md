# Proposal

## Why

Issue [#35](https://github.com/rocker-code/m2t/issues/35) removes per-invocation Composer credential exports and the temptation to read `auth.json` from a consumer checkout. Today vendor builds use `COMPOSER_AUTH` or `M2T_COMPOSER_AUTH_FILE`; cached runs bypass credential checks, and `exec` uses a separate path.

## What Changes

- Resolve only the executing user's `$HOME/.composer/auth.json`, validate it before vendor-dependent environment preparation even on cache hits, and provide actionable, non-secret errors for missing, unreadable or malformed input.
- **BREAKING:** Stop using `COMPOSER_AUTH` and `M2T_COMPOSER_AUTH_FILE` as credential-source overrides. Keep the secret confined to ephemeral dependency builders; never pass it to the executed tool or persist it in cache, snapshot, image or run records.
- Keep vendor-independent commands credential-free. In particular, the now-delivered #38 strict unselected `m2t exec -- php -v` fast path stays independent; #35 does not broaden it or weaken locked-project full-path `exec` behavior.
- Preserve #36's bounded, identity-checked recovery of previously orphaned disposable exec volumes even when a later locked-project `exec` lacks Composer credentials; recover before auth preflight, without preparing source, image, vendor or cache on auth failure.
- Migrate the two repository-owned CI consumers (`.github/workflows/benchmark.yml` and `graphql-consumer-example.yml`) from `COMPOSER_AUTH` injection to a private fixed-HOME file with guaranteed cleanup, including cold/warm runs. This does not change the consumer repository's workflow.
- Use host Python 3 only for credential-dependent CLI preflight: explicitly document this additional prerequisite for source-checkout usage, ensure the Bats image contains it and prove it in CI. The already merged global installer requires Python 3; vendor-independent commands stay Docker-only.
- Update the CLI help, agent skill and user documentation for the fixed path, without modifying consumer projects or changing the global installer from #31.

## Capabilities

### New Capabilities

- `composer-vendor-credentials`: Fixed-path credential preflight and confinement for vendor-dependent CLI operations.

### Modified Capabilities

- `container-php-execution`: `exec` vendor preparation and its credential boundary now use the same fixed-path policy while independent execution stays credential-free.
- `environment-diagnostics`: `doctor` reports availability only for the fixed HOME file, ignoring legacy overrides; it remains read-only and does not validate JSON or require Python.
- `test-run-registry`: Run records continue to omit the fixed credential path and contents, replacing the old override-specific scenario.

## Impact

`skills/m2t-integration-tests/scripts/lib/vendor.sh`, `cmd_exec.sh`, `cmd_doctor.sh`, `cmd_test.sh`, `cmd_unit.sh`, `cmd_graphql.sh`, `cmd_batch.sh`, `cli.sh`; Bats and live test fixtures (including doctor), `tests/Dockerfile`, `.github/workflows/benchmark.yml` and `graphql-consumer-example.yml`; README, Wiki and skill. Host Python 3 becomes a documented prerequisite for vendor-dependent CLI operations (including source checkout); no host PHP/Composer, new secret store, worktree secret copy, production runner image change or #31 installer modification. The #31 merged installer is an onboarding coordination point, not a hard dependency for these CLI behaviors.
