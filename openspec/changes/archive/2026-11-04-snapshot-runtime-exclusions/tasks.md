# Tasks

## 1. Shared runtime catalog and readability preflight

- [x] 1.1 Add `runner/bin/m2t-snapshot-lib.sh` with the `src/`-relative runtime catalog (design Decision 1), an rsync-exclude emitter for the `/` (vendor) and `/src/` (sync, plus repository-root `.env`) anchors, and a readability preflight that prunes the catalog and existing exclusions and dies with `<phase>: cannot read required input src/<path>` (design Decision 2); verify with new `tests/runner/snapshot.bats` cases for emitted paths in both anchors, for a mode-000 catalog file ignored by the preflight, for a mode-000 non-catalog file and unreadable directory reported with phase and path, and for a dangling symlink that is not reported.
- [x] 1.2 Add a `/src` directory owned by `m2t` to `tests/Dockerfile` and teardown cleanup in `snapshot.bats`; verify `tests/run.sh tests/runner/snapshot.bats` passes and `tests/run.sh` (all suites) still passes.

## 2. Vendor build boundary

- [x] 2.1 Make `runner/bin/m2t-vendor-build` source the helper, run the preflight (phase `vendor build`, code 70) after clearing the marker and volume, and apply the catalog excludes to the `/src/src/` copy; verify with `snapshot.bats` cases T1 (mode-000 `app/etc/env.php` and `nginx.conf`, fixture with an empty lock and real `composer install`: exit 0, marker present, catalog absent from `/build` and the output), T4 (root `post-install-cmd` script reading a versioned file succeeds) and T3 (mode-000 required file: exit 70, message has `vendor build` and the path, no marker).
- [x] 2.2 Change the `m2t_vendor_build` failure message in `skills/m2t-integration-tests/scripts/lib/vendor.sh` to stop blaming Composer, keeping exit-code mapping and key derivation unchanged; add a `tests/cli/vendor.bats` case showing a change only to `src/app/etc/env.php` keeps the key; verify `tests/run.sh tests/cli/vendor.bats` passes.

## 3. Instance snapshot boundary

- [x] 3.1 Make `runner/bin/m2t-sync` source the helper, `rm -f` catalog paths under `/app` and apply catalog filters in both scopes (keeping integration's `app/code/Magento` exclusion and GraphQL's test-module handling), and run the preflight with phase `integration snapshot`/`GraphQL snapshot` (code 78) before rsync; verify by extending `tests/live/graphql-sync.sh` with mode-600 catalog files and pre-seeded stale `/app` copies (absent after each scope, templates and sources present), source hash/mode/owner unchanged, and an unreadable required file under `--cap-drop DAC_OVERRIDE --cap-drop DAC_READ_SEARCH` exiting 78 with scope and path; run it against a candidate image built from this branch.
- [x] 3.2 Update `README.md`: readability paragraph lists the runtime files that are never read, a troubleshooting row for `cannot read required input`, and the extended `graphql-sync.sh` description; verify the documented paths match the catalog in `m2t-snapshot-lib.sh`.

## 4. Integration checks

- [x] 4.1 Run ShellCheck as CI does (`runner/bin` shell scripts, `lib/*.sh`, `tests/live/*.sh`), `tests/run.sh`, `tests/image-smoke.sh <candidate>`, `tests/live/graphql-sync.sh <candidate>` and `openspec validate snapshot-runtime-exclusions --strict`; all pass.
- [x] 4.2 Candidate-image smoke in the owner's consumer checkout with `src/app/etc/env.php` and `src/nginx.conf` in mode 600 and no `safe-snapshot-433`: `M2T_RUNNER_IMAGE=<candidate> m2t test <focused consumer integration test>` and `m2t graphql --adapter rancho <focused GraphQL test>` reach PHPUnit and pass; record `git status --porcelain --ignored` and `stat` of the protected files before and after (identical), exit codes, then `tests/live/no-credentials.sh <auth.json> <logs>`.

## Workflow follow-up

- After merge, repeat the 4.2 smoke with the image published by `runner-image.yml`, selected by immutable digest with no `M2T_RUNNER_IMAGE` local override, and record the merged SHA, digest, fixture SHA, test counts and outcome on issue #13 (AC6).
- Archive the change on the feature branch after verification and strict validation, per the openspec-workflow contract.
