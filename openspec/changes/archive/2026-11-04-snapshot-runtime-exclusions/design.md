# Design

## Context

See proposal.md, Why. The current copies at base `eb40523`:

```
host worktree (ro bind /src)
  |
  +-- m2t-vendor-build (uid 10001, one-shot container)
  |     rsync /src/src/ -> /build   excl: vendor generated var dev/tests/integration/tmp
  |     composer install in /build; rsync /build/vendor -> volume; touch .m2t-complete
  |
  +-- m2t-sync (root, in the instance runner; /app is a named volume reused across runs)
        rsync --delete /src/ -> /app  excl: .git src/vendor src/generated src/var src/dev/tests/integration/tmp
          integration: + excl src/app/code/Magento
          graphql:     + filter src/app/etc/env.php src/auth.json src/.env /.env
                         src/dev/tests/api-functional/config/install-config-mysql.php
                       + rm -f of those paths in /app
```

- rsync on an unreadable file exits 23. Under `set -e` the vendor build stops before `touch "$marker"`, so a completion marker is already never written. `vendor.sh` maps the exit to 70 with "see the Composer output above", which is misleading here. The sync reports a generic "cannot snapshot the worktree" (78) that names no path.
- rsync exclusions also protect receiver files from `--delete`, which is why GraphQL already uses an explicit `rm -f`. `--delete-excluded` is not an option: it would empty the `vendor`/`generated`/`var` mount points.
- Inventory of inputs each phase really reads (evidence: fixture `src/composer.json` at the time of the incident, the runner scripts and the compose files):
  - Composer and plugins: `composer.json`, `composer.lock`, autoload paths (`app/etc/NonComposerComponentRegistration.php`, `app/code`, `setup/src`), `grumphp.yml`, and the `magento2-base` override deploy target tree (written into `/build`). Plugins: magento/*, laminas-dependency, php-http/discovery, phpro/grumphp, phpstan installer, phpcs installer. No root scripts. None of them reads `env.php`, `nginx.conf`, `auth.json` or `.env`. Credentials come only from `COMPOSER_AUTH` (vendor-cache spec), so a copied `src/auth.json` was never a supported credential source.
  - Integration: `app/autoload.php`, `app/etc/vendor_path.php`, `app/etc/di.xml`/`db_schema.xml`/`config.php`, `dev/tests/integration/**` including `install-config-mysql.php.dist`. The install config is generated into `/m2t/etc` and selected through the prepend's `TESTS_INSTALL_CONFIG_FILE`. The consumer's CI integration job runs on a fresh checkout that has no `env.php`, `auth.json`, `.env` or generated install config, which shows integration does not need them.
  - GraphQL: `env.php.template`, `api-functional/config/install-config-mysql.php.dist`, the PHPUnit XML dist and `docker/db/dump.sql`, all rendered by `m2t-graphql`. HTTP is PHP's built-in server (`compose/graphql.yaml`), not nginx.
  - `nginx.conf` is tracked in the test project, but mode 600 locally (observed: `600 beto src/nginx.conf`, `600 beto src/app/etc/env.php` in the owner's checkout). No phase has a consumer for it, so it is "dispensable" in the issue's terms and goes in the catalog.

## Goals / Non-Goals

**Goals:**
- One runtime catalog shared by the three copies.
- A specific per-path diagnostic for unreadable required inputs, with no complete marker or proceeding run.
- Stale catalog copies removed from reused `/app` volumes in both scopes.
- Representative tests per boundary, plus a published-image smoke without the `safe-snapshot-433` override.

**Non-Goals:**
- Changing `cmd_test.sh`, `cmd_graphql.sh`, `instance.sh` or exit-code semantics (owned by sibling issues #11, #12 and #14).
- An allowlist copy (an incomplete allowlist risks dropping plugin inputs) or relaxing host permissions (chmod/ACL/running the builder as root).
- Broader ignored-file pruning (e.g. repository-root `db/` data directories, `.env.*` variants, `pub/static` links). These are not observed blockers and `.env.example`-style files can be versioned templates.

## Decisions

1. **Exact-path denylist catalog in one sourced helper** (`runner/bin/m2t-snapshot-lib.sh`, sourced by `m2t-vendor-build` and `m2t-sync` next to `m2t-lib.sh`). It defines the `src/`-relative catalog and emits rsync `--exclude=` arguments for a given anchor (`/` for the vendor copy rooted at `src/`, `/src/` for the sync rooted at the repository), with the repository-root `.env` added only for the sync. Alternatives rejected: an allowlist (incomplete plugin inputs, the issue's own limit), glob patterns such as `.env*` (would drop versioned templates), and keeping per-script lists (they already drifted). A separate file instead of growing `m2t-lib.sh` keeps the parallel siblings' edit sets disjoint. `runner/Dockerfile` already copies all of `runner/bin/`, so the Dockerfile does not change.
2. **Readability preflight before rsync.** Each phase runs `find` over the copy root, pruning the catalog and the existing exclusions, and lists entries the current user cannot read (regular files: `-type f ! -readable`; directories: `-type d` not readable or not executable), including `find`'s own permission errors. Symlinks are not tested and not followed: rsync `-a` copies them as links without reading the target, and consumer checkouts contain dangling absolute `pub/static` links (incident evidence) that must not become false failures. If any are found, it calls `m2t_die` with `"<phase>: cannot read required input src/<path>"` (up to a bounded number of paths, then a count). Vendor build: code `M2T_EX_VENDOR` (70), raised after the existing `rm -f "$marker"` and volume emptying, so no marker ever exists. Sync: `M2T_EX_CONFIG` (78) with phase `integration snapshot`/`GraphQL snapshot`. An rsync failure after a clean preflight (a race) still fails with the existing code and message. Alternative rejected: parsing rsync's stderr (depends on message format, and reports only the first error per directory).
3. **Stale removal by explicit `rm -f` of catalog paths under `/app`** in both scopes, before rsync. This generalizes the existing GraphQL `rm -f`, and the GraphQL adapter later writes its own sandbox `env.php` and install config exactly as it does today.
4. **`vendor.sh` passes the code through unchanged.** It still maps non-76 failures to 70. Only its message changes to "see the output above" so it does not blame Composer for a preflight failure. Key derivation (`m2t_vendor_key`) and marker checks stay as they are.
5. **Tests by boundary (risk-based matrix):**

| Scenario | Criterion / risk | Layer | Proving test |
|---|---|---|---|
| T1 vendor: env.php + nginx.conf unreadable (mode 000 as runner user), fixture lock with no packages | AC1, AC5; spec "Protected runtime files" | Runner (bats, `tests/run.sh`, CI) | New `tests/runner/snapshot.bats`: run `m2t-vendor-build` on a `/src/src` fixture with a stub `composer` on `PATH` that records `/build` contents (or a real `composer install` of an empty lock); assert exit 0, marker present, no catalog file in `/build` or the output |
| T4 vendor: root `post-install-cmd` script reads a versioned file | AC2/T4; versioned inputs preserved | Runner (bats, real Composer with empty lock, offline) | Same file, extended fixture |
| T3 vendor: non-catalog required file mode 000 | AC3, AC4; no marker | Runner (bats) | Assert exit 70, stderr contains `vendor build` and `src/<path>`, marker absent |
| Catalog helper emits identical paths for both anchors | Drift between phases | Runner (bats) | Same file |
| T1/T2 sync, both scopes: mode-600 runtime files, pre-seeded stale `/app` copies | AC1, AC2, AC5 | Live Docker (`tests/live/graphql-sync.sh`, extended) | Assert catalog absent from `/app` in both scopes, templates and sources present, source hashes, modes and owners unchanged |
| T3 sync: required file unreadable to root | AC3 | Live Docker, same script | Run the sync container with `--cap-drop DAC_OVERRIDE --cap-drop DAC_READ_SEARCH` on a mode-600 file owned by the host user; assert exit 78 with scope and path |
| Cache key unaffected by runtime files | AC4 | CLI bats (`tests/cli/vendor.bats`, existing key tests) | Existing tests reused; add one case changing `src/app/etc/env.php` |
| Published image without override | AC6 | Live smoke (owner checkout, post-merge) | `m2t test` with focused consumer integration test and `m2t graphql --adapter rancho` with focused test on the published image digest, fixture `env.php`/`nginx.conf` mode 600, no `M2T_RUNNER_IMAGE` override; record digest, exit codes, worktree `git status --porcelain --ignored` + `stat` before/after; then `tests/live/no-credentials.sh` |

   `tests/Dockerfile` gains a `/src` directory owned by `m2t` so the runner-side vendor-build test can use the script's fixed paths without an environment seam. A test teardown empties `/src`, `/build` and `/m2t/vendor-out`. The bats tests run as uid 10001. Mode 000 as owner produces the same EACCES equivalence class as "mode 600 owned by another user".

## Expected touched files (for parallel scheduling)

- `runner/bin/m2t-snapshot-lib.sh` (new): catalog plus preflight function.
- `runner/bin/m2t-vendor-build`: source the helper, preflight, catalog excludes.
- `runner/bin/m2t-sync`: source the helper, preflight per scope, catalog filters for both scopes, stale `rm -f`.
- `skills/m2t-integration-tests/scripts/lib/vendor.sh`: `m2t_vendor_build` failure message wording only.
- `tests/runner/snapshot.bats` (new), `tests/Dockerfile`, `tests/live/graphql-sync.sh`, `tests/cli/vendor.bats` (one case).
- `README.md`: requirements paragraph (~line 58), troubleshooting table (~line 544), live-test list (~line 603). This is the only file with plausible sibling overlap; the edits are small and local.
- Not touched: `cmd_test.sh`, `cmd_graphql.sh`, `instance.sh`, `m2t-lib.sh`, `m2t-graphql`, compose files.

## Risks / Trade-offs

- [A project's Composer plugin reads a catalog file] → The vendor build would then miss it. Mitigation: the inventory above shows no such reader for the consumer's plugins, and credentials have a supported channel. The catalog is explicit and easy to adjust.
- [`find` preflight cost on a large tree] → One metadata-only pass over `src/` minus `vendor`/`var`/`generated`, typically well under a second compared with minutes of `composer install`. Sync already does a full rsync scan per run.
- [Preflight/rsync race on files changing mid-copy] → rsync failure still fails the phase with its existing code. No marker is written and the run does not proceed.
- [Image change invalidates all vendor keys] → One rebuild per lock after upgrading, the same as any runner image release.
- [Integration snapshot no longer has `env.php`] → The integration framework uses its own sandbox `etc/` and m2t's generated install config, and the consumer CI pipeline runs without `env.php`. Proven by the live smoke in the matrix.

## Migration Plan

No data migration. A reused `/app` volume is cleaned on its next sync. Old vendor volumes are left for `m2t gc`. Rollback: revert the image. Excluded files simply reappear in snapshots, as before.
