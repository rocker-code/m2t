# Proposal

## Why

Issue rocker-code/m2t#13. In Rancho PR #437 (milestone 31) the vendor build stopped before PHPUnit because the unprivileged builder (uid 10001) could not read `src/app/etc/env.php` and `src/nginx.conf`, both mode 600 in the developer checkout. Neither file is an input of any runner phase. The coordinator had to build a local `m2t-runner:safe-snapshot-433` image to continue. The three worktree copies (vendor build, integration sync, GraphQL sync) also disagree about which host runtime files they import. Integration currently copies the checkout's development `env.php`, `auth.json` and `.env` into the instance snapshot.

## What Changes

- One catalog of host runtime files that no phase reads or copies: `app/etc/env.php`, `auth.json`, `.env`, `nginx.conf`, the generated `dev/tests/integration/etc/install-config-mysql.php` and `dev/tests/api-functional/config/install-config-mysql.php` (all relative to `src/`), plus the repository-root `.env`. Versioned templates (`*.dist`, `*.sample`, `*.template`) and every other versioned input stay in the copy.
- `m2t-vendor-build` copies `src/` minus that catalog (plus the existing `vendor`/`generated`/`var`/integration `tmp` exclusions). Mode-600 runtime files no longer block the build. The vendor key is still derived from `composer.json`, `composer.lock` and the image ID.
- `m2t-sync` applies the same catalog in both the integration and GraphQL scopes. It also deletes any catalog path already left in a reused `/app` snapshot volume, in both scopes.
- Before copying, both phases check that every remaining entry is readable. An unreadable entry fails with a diagnostic that names the phase and the worktree-relative path. The vendor build exits with the existing vendor code (70) and writes no completion marker. The sync exits with the existing configuration code (78), and the run does not proceed.
- Test configuration keeps coming only from the existing isolated generators: `m2t-install-config` for integration, the GraphQL adapter's env/install-config rendering for GraphQL.
- Tests for each copy boundary, README updates (the readability requirement now has documented exceptions, plus a troubleshooting row), and published-image smoke evidence showing `safe-snapshot-433` is no longer needed.
- No **BREAKING** change: exit codes, the cache key formula, CLI flags and the snapshot layout stay the same. The only difference integration users see is that the snapshot no longer contains the checkout's development `env.php`/`auth.json`/`.env`/`nginx.conf`, which the integration framework never read.

## Capabilities

### New Capabilities
- `worktree-snapshot-boundaries`: which worktree entries each preparation phase (vendor build, integration snapshot, GraphQL snapshot) copies or excludes, how stale excluded copies are removed, and how unreadable required inputs fail.

### Modified Capabilities
- None. `graphql-functional-sandbox` ("Host source integrity", "Missing or unsafe project inputs") and the in-flight `vendor-cache` requirements (key, atomic builds) stay as they are. This change adds a dedicated boundary capability and reuses them.

## Impact

- Runner image: `runner/bin/m2t-vendor-build`, `runner/bin/m2t-sync`, a new sourced helper `runner/bin/m2t-snapshot-lib.sh` (shared catalog and readability check), and possibly the wording of the failure message in `skills/m2t-integration-tests/scripts/lib/vendor.sh`.
- Tests: new `tests/runner/snapshot.bats` (runs in `tests/run.sh`/CI), `tests/Dockerfile` (a writable `/src` for runner-side vendor-build tests), and an extended `tests/live/graphql-sync.sh` covering both scopes.
- Docs: `README.md` (requirements section, troubleshooting table, live-test list).
- Every existing vendor cache key changes once, because the runner image ID changes. That means one rebuild per lock, which happens on any image upgrade anyway.
- Independent of #11, #12 and #14. No change to `cmd_test.sh`, `cmd_graphql.sh` or `instance.sh`.
