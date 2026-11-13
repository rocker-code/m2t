# Tasks

## 1. Fixed-path credential reader and Magento vendor path

- [ ] 1.1 Add host `python3` availability check and a shared `$HOME/.composer/auth.json` JSON preflight/builder-only reader in `vendor.sh`, with safe diagnostics for missing, unreadable, invalid JSON or missing validator; replace legacy override resolution. Verify focused `tests/cli/vendor.bats` with isolated HOME and PATH missing Python, proving no Docker/cache effects or secret in stub logs.
- [ ] 1.2 Install Python 3 explicitly in the Bats-only `tests/Dockerfile` (not `runner/Dockerfile`) and have the Bats image/CI prove `command -v python3` plus a real valid/invalid JSON preflight before executing the focused CLI suite; verify image build, invocation and `tests/run.sh tests/cli/vendor.bats` on the resulting image. Document the new source-checkout runtime prerequisite in README without adding host PHP/Composer.
- [ ] 1.3 Place preflight in `test`, `unit`, `graphql` and grouped test/resume before Docker/image/cache/service preparation, while keeping the required test-run record before preparation. Verify focused Bats cold/warm cache, grouped resume, run-registry failure recording and no-cache-mutation cases in `tests/cli/`.

## 2. Generic exec and secret boundaries

- [ ] 2.1 Use the shared credential preflight for locked-project `exec` before source copy/image preparation, including cache hits; keep lockless `exec` free of auth checks, stop reading override variables and confine the value to the ephemeral builder. Verify focused `tests/cli/exec.bats` for cache hit/miss, absent/invalid fixed file and harmless ambient overrides.
- [ ] 2.2 Update synthetic live fixtures in `tests/live/exec.sh`, `vendor-build.sh`, `unit.sh` and `no-credentials.sh` as needed to use isolated fixed-path HOME files; verify live Docker smoke when available or explicitly report environment prerequisite, checking runner environment, logs, args, images, caches and worktree integrity without logging secret values.

## 3. Repository-owned CI consumers

- [ ] 3.1 Migrate `.github/workflows/benchmark.yml` to check existing GitHub secrets and Python 3, create a private `$HOME/.composer/auth.json` in one setup step without value on argv/log, remove the COMPOSER_AUTH injection from the benchmark run, and add final unconditional cleanup of the owned file. Verify a static workflow regression check and a synthetic-secret cold/warm runner smoke or report the hosted secret-dependent dispatch as pending.
- [ ] 3.2 Migrate `.github/workflows/graphql-consumer-example.yml` similarly: private fixed-HOME setup before both runs, no COMPOSER_AUTH in either run environment, `if: always()` cleanup after artifact upload and scoped teardown. Verify static workflow assertions of ordering/cleanup and retain the cold/warm command/status gates; real hosted dispatch is required to claim operational proof.

## 4. User-facing migration and final integration checks

- [ ] 4.1 Update CLI help, `skills/m2t-integration-tests/SKILL.md`, README, `docs/wiki/`, `docs/README.quickstart.md` and relevant live test usage, removing manual-export guidance and documenting fixed path, host Python 3 on vendor operations, errors and existing #38 fast-path dependency. Verify documentation grep and help/skill tests; retain runtime-secret exclusions for project auth files.
- [ ] 4.2 Run focused CLI/runner Bats and repository-required ShellCheck/image smoke gates on the final implementation candidate; verify tests and exact executed commands/results, and strict OpenSpec validation. Record any Docker/host limitations rather than claiming unrun tests passed.

## Workflow follow-up

- Archive and sync the validated delta only after implementation verification and required tests; include archive and updated main specs in the same PR.
