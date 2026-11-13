# Tasks

## 1. Fixed-path credential reader and Magento vendor path

- [ ] 1.1 Implement shared `$HOME/.composer/auth.json` preflight and builder-only reader in `vendor.sh`, with safe diagnostics for missing, unreadable and invalid JSON; replace legacy override resolution. Verify focused `tests/cli/vendor.bats` with an isolated HOME and no secret in stub logs.
- [ ] 1.2 Place preflight in `test`, `unit`, `graphql` and grouped test/resume before Docker/image/cache/service preparation, while keeping the required test-run record before preparation. Verify focused Bats cold/warm cache, grouped resume, run-registry failure recording and no-cache-mutation cases in `tests/cli/`.

## 2. Generic exec and secret boundaries

- [ ] 2.1 Use the shared credential preflight for locked-project `exec` before source copy/image preparation, including cache hits; keep lockless `exec` free of auth checks, stop reading override variables and confine the value to the ephemeral builder. Verify focused `tests/cli/exec.bats` for cache hit/miss, absent/invalid fixed file and harmless ambient overrides.
- [ ] 2.2 Update synthetic live fixtures in `tests/live/exec.sh`, `vendor-build.sh`, `unit.sh` and `no-credentials.sh` as needed to use isolated fixed-path HOME files; verify live Docker smoke when available or explicitly report environment prerequisite, checking runner environment, logs, args, images, caches and worktree integrity without logging secret values.

## 3. User-facing migration and final integration checks

- [ ] 3.1 Update CLI help, `skills/m2t-integration-tests/SKILL.md`, README, `docs/wiki/`, `docs/README.quickstart.md` and relevant live test usage, removing manual-export guidance and documenting fixed path, errors and existing #38 fast-path dependency. Verify documentation grep and help/skill tests; retain runtime-secret exclusions for project auth files.
- [ ] 3.2 Run focused CLI/runner Bats and repository-required ShellCheck/image smoke gates on the final implementation candidate; verify tests and exact executed commands/results, and strict OpenSpec validation. Record any Docker/host limitations rather than claiming unrun tests passed.

## Workflow follow-up

- Archive and sync the validated delta only after implementation verification and required tests; include archive and updated main specs in the same PR.
