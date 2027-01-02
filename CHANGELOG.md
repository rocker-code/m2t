# Changelog

## Unreleased

### Added

- `m2t static <file.php>` runs Magento’s native `testStrictTypes` on one Magento-relative file without starting application services. Use `--junit` to export the result to a new file. The [compatibility matrix](docs/wiki/Magento-Matrix.md) includes Static on all three Magento lines ([#124](https://github.com/rocker-code/m2t/issues/124)).
- `m2t rest <test-path>` runs a native Magento REST test file in a disposable store. Use `--filter` for one method and its datasets, `--resource` for one required permission, and `--junit` for a sanitized report. Protected access is disabled by default. REST adds three checks to the [compatibility matrix](docs/wiki/Magento-Matrix.md), bringing the total to fifteen ([#125](https://github.com/rocker-code/m2t/issues/125)).
- `m2t soap <test-path>` runs native Magento SOAP tests in a disposable store and verifies the local WSDL and operation response. Use `--resource` to grant one required permission and `--junit` to export a sanitized report. The [compatibility matrix](docs/wiki/Magento-Matrix.md) now requires eighteen checks, including SOAP on all three Magento lines ([#126](https://github.com/rocker-code/m2t/issues/126)).
- `m2t functional <target>` runs one guest storefront MFTF test in an isolated headless browser. Use `M2tStorefrontProductTest` to follow a product link and check its visible SKU, or select a [supported project XML file](docs/wiki/Daily-use.md#check-a-storefront-in-a-browser). Use `--junit` for a sanitized report. Functional adds three checks to the [compatibility matrix](docs/wiki/Magento-Matrix.md), bringing the total to 21 ([#127](https://github.com/rocker-code/m2t/issues/127)).

## 0.4.4 — 2026-12-31

### Added

- Global installation and updates register [m2t-setup](skills/m2t-setup/SKILL.md) alongside `m2t-integration-tests` for OpenCode and Codex. Copy the [setup prompt](docs/wiki/Agents.md#configure-a-project) from any of the 16 languages on [m2t.run](https://m2t.run/#prompt) and paste it into a fresh session in your Magento project. The skill guides Magento and PHPUnit selection, asks before creating files or preparing images, and reports missing inputs without running tests ([#255](https://github.com/rocker-code/m2t/issues/255)).

### Fixed

- `m2t init`, `unit`, `test` and `graphql` now select a [runtime profile](skills/m2t-integration-tests/compatibility.md) for Magento `2.4.7`, `2.4.8` and `2.4.9` with or without a valid `-pN` suffix. For example, `2.4.8-p4` selects `m248` while retaining its exact version for dependency and runtime checks. Existing projects need no configuration or lockfile changes. Operators must [deploy both updated bootstrap scripts](docs/installation-global.md#release-operator-handoff) before publishing policy schema 2 packages. The scripts also accept the original `0.4.3` package ([#254](https://github.com/rocker-code/m2t/issues/254)).

## 0.4.3 — 2026-12-30

### Added

- The website offers a reversible [analytics choice](docs/site-analytics.md) in all 16 languages. Analytics loads only after consent and does not run in the CLI or installer ([#145](https://github.com/rocker-code/m2t/pull/145)).
- The README and [localized compatibility table](https://m2t.run/#compatibility) show verified Magento results for `main`, with the tested revision, runtime versions and source run. The [troubleshooting guide](docs/wiki/Troubleshooting.md#switch-branches-and-retry-a-download) explains branch changes and interrupted image downloads ([#123](https://github.com/rocker-code/m2t/issues/123)).
- Trusted revisions now run [nine native Magento checks](docs/wiki/Magento-Matrix.md) covering Unit, Integration and GraphQL on 2.4.7, 2.4.8 and 2.4.9. Maintainers can retry individual checks. Release promotion requires successful results for all nine ([#122](https://github.com/rocker-code/m2t/issues/122)).
- Release packages now include a [verified catalog of nine Linux amd64 images](docs/installation-global.md#release-operator-handoff), including PHP 8.3, 8.4 and 8.5 runners. The installed default remains PHP 8.4 with OpenSearch Minimum. Operators must deploy both updated bootstrap scripts before the first catalog release ([#139](https://github.com/rocker-code/m2t/issues/139)).
- Release builds now validate and bundle an [offline compatibility matrix](skills/m2t-integration-tests/compatibility.md) for Magento `2.4.7-p10`, `2.4.8-p5` and `2.4.9`. The internal resolver checks local Composer metadata and reports conflicting or unsupported versions ([#138](https://github.com/rocker-code/m2t/issues/138)).

### Changed

- **Breaking:** `m2t unit`, `test` and `graphql` now require a supported Magento version and matching lock, and verify the [selected runtime](skills/m2t-integration-tests/compatibility.md) on each invocation. Remove conflicting image overrides before switching stores. Incompatible environments retain separate writable state; preview scoped cleanup with `m2t down --dry-run` ([#121](https://github.com/rocker-code/m2t/issues/121)).
- **Breaking:** `m2t init` now requires Docker and an exact supported Magento version. It verifies the selected runner and services for available suites before writing files, reuses cached images offline and reports [image counts in JSON v1](docs/README.quickstart.md#init-results). Existing project files need no migration ([#141](https://github.com/rocker-code/m2t/issues/141)).
- [Global installation and updates](docs/installation-global.md) for catalog releases now verify the CLI, skills and image metadata without Docker. `m2t --version` reports the installed release. Runtime commands verify cached images and pull only missing digests; standalone `m2t exec -- php -v` defaults to PHP 8.4. Historical installers still pull both images during setup ([#140](https://github.com/rocker-code/m2t/issues/140)).

### Security

- The `test` check now runs Trivy on pull requests and pushes to `main`. It scans the checkout and both local test images, reports blockers and warnings by target, and keeps secret matches private ([#99](https://github.com/rocker-code/m2t/issues/99)).
- OpenSearch Minimum `3.10.0-m2t.2` updates Ubuntu security packages and the `transport-grpc` module’s Guava and failureaccess libraries. The SSH test fixture now runs as an unprivileged user.

## 0.4.2 — 2026-12-29

The [0.4.1 release workflow](https://github.com/rocker-code/m2t/actions/runs/52457573408) published the images but failed during installed CLI verification. It did not complete the release or promote the images. See [0.4.1](#041--2026-12-29) for earlier changes since `0.2.2`.

### Changed

- Project guides, Wiki sources, benchmark reports and release summaries now use English. The guides distinguish stable installation from experimental pins and explain how to preview cleanup for a single sandbox. The site retains all 16 languages ([#98](https://github.com/rocker-code/m2t/issues/98)).

### Fixed

- During release verification, the non-root runner can now read the Magento fixture configuration and project files when it rechecks GraphQL inputs. The mount stays read-only, and Git metadata and fetch credentials remain private.

## 0.4.1 — 2026-12-29

This section covers changes since `0.2.2`. Publication of `0.4.0` stopped before verification on an installed Magento instance.

### Added

- [`m2t git`](docs/git/README.md) runs Git and PHP hooks in the container without requiring PHP on the host. It uses the selected worktree's real index and prepares Composer dependencies for commit hooks ([#87](https://github.com/rocker-code/m2t/pull/87)).
- The [CI guide](docs/wiki/CI.md) provides a [GitHub Actions workflow](examples/github-actions/m2t.yml) for Magento unit tests on protected branch pushes. It reports the test count and fails on zero tests. Use experimental prerelease `0.3.0-rc.4` only in disposable environments with trusted code and dependencies ([#94](https://github.com/rocker-code/m2t/issues/94)).
- The [M2T site](https://m2t.run/) links the approved stable version beside the logo to release notes. Hourly GitHub checks omit the number when verification fails ([#96](https://github.com/rocker-code/m2t/issues/96)).
- The [M2T site](https://m2t.run/) now supports 16 languages, including right-to-left Arabic and Hebrew. The globe beside GitHub works even with mobile navigation closed ([#111](https://github.com/rocker-code/m2t/issues/111)).
- The [M2T site](https://m2t.run/) added Brazilian Portuguese and Spanish including agent prompts. Language selection retains the current section and remembers preferences where supported ([#91](https://github.com/rocker-code/m2t/issues/91)).
- The English landing page illustrates isolated worktree testing and `.m2t/config.json` with copyable project setup, testing and Git review prompts ([#88](https://github.com/rocker-code/m2t/issues/88)).
- `m2t test --test-memory` measures PHP allocation changes per test, including isolated PHPUnit 10.5 processes. Private logs retain samples, rank up to five largest increases and mark partial or unavailable results ([#69](https://github.com/rocker-code/m2t/issues/69)).
- Standalone `m2t test` reports effective PHP memory limit and peak allocation when available. The summary flags confirmed exhaustion in the main PHPUnit process and keeps the native error in the private log ([#68](https://github.com/rocker-code/m2t/issues/68)).
- `m2t init --json` detects Magento under `src/`, at root or in a subdirectory, creates test configuration without overwriting files and reports which suites have the required files. Select among multiple installations with `--magento-root`.
- `m2t e2e` serves a Magento API on `127.0.0.1` for external clients without PHPUnit. With a versioned adapter and `--sandbox-id`, agents can resume, seed scenarios, restore initial data and retire only that environment. All five actions support `--json` ([#70](https://github.com/rocker-code/m2t/issues/70)).
- `m2t logs` shows the last 100 private log lines for the worktree's latest execution. Use `m2t logs <id> --tail 30` for an excerpt or `m2t logs -f` in another terminal to follow new lines. Agents may follow only on explicit user request ([#55](https://github.com/rocker-code/m2t/issues/55)).
- `m2t gc selected` uses summary IDs to remove inactive disposable `exec` containers or stop idle OpenSearch from the last standalone integration test. Preview targets with `--dry-run` and confirm with `--yes`. The next compatible `m2t test` resumes search with the same data ([#57](https://github.com/rocker-code/m2t/issues/57)).

### Changed

- **Operator migration:** after [one-time setup](docs/installation-global.md#release-operator-handoff) of `tag-v1`, an administrator pushing a new protected version tag authorizes automatic publication. The workflow tests installed Magento search before completing the Release and verifies anonymous downloads and pulls. Recovery uses original artifacts. Preserve old approval protections through migration. Release vulnerability and license scans are deferred; maintainers must satisfy redistribution obligations before tagging ([#132](https://github.com/rocker-code/m2t/issues/132)).
- The [stock runner](docs/wiki/Runner-image.md) separates PHP extension compilation from the test image. Building extensions such as PCOV requires a [custom image](docs/wiki/PHP-tools-and-hooks.md). OpenSearch Minimum remains at `3.10.0-m2t.1`.
- Release preparation checks that component inventories and provenance identify each runtime manifest. Only verified stable versions may advance runner `latest` and `<major>.<minor>` tags.
- README and site separate install and update prompts for OpenCode and Codex and give one terminal command per action. Truncated scripts cannot start installation. Replace older verification commands with [current examples](docs/installation-global.md). Anonymous stable installation and update still await public validation ([#93](https://github.com/rocker-code/m2t/issues/93)).
- The skill and documentation teach agents to wait for long M2T executions without repeated progress queries, resume with the same ID and verify final results before claiming success ([#67](https://github.com/rocker-code/m2t/issues/67)).
- **Breaking:** installation and update require an approved release containing the new CLI and skill package. Stable is the default; `--version` pins an exact version. Both scripts verify runner and OpenSearch by digest before activation. Explicit `0.3.0-rc.4` installation was verified [without GitHub or GHCR login](docs/wiki/CI.md). Magento Composer credentials remain required for private dependencies ([#77](https://github.com/rocker-code/m2t/issues/77)).
- Project selection makes fewer filesystem queries during test preparation. `m2t db:sql` and `m2t reset` no longer walk the application tree to compute snapshot exclusions.
- **Breaking:** `unit`, `test` and `graphql` require initialization. Run `m2t init --json`, review and track the [generated files](docs/wiki/Configuration.md). Test paths are relative to the configured Magento root. Remove GraphQL `--adapter` and `M2T_GRAPHQL_ADAPTER` and supply a synthetic dump compatible with the project test key. E2E retains its own adapter.
- The repository no longer distributes local agent integrations in `.agents/`, `.claude/` and `.opencode/`. Install OpenSpec skills and commands separately in new clones. Existing local files are preserved.

### Fixed

- The release workflow sends the appropriate `Accept` header when downloading the original package and images from GitHub Actions. This prevents HTTP 415 errors and preserves byte-for-byte comparison with files already attached to the release ([#134](https://github.com/rocker-code/m2t/issues/134)).
- Ctrl+C immediately after a new `m2t logs -f` line exits the reader with 130 without stopping the test or reporting an access failure.
- The GraphQL runner recognizes declarative Magento 2.4.9 installations with empty `setup_module` and applied patches ([#97](https://github.com/rocker-code/m2t/pull/97)).

## 0.2.2 — 2026-11-30

Includes v0.2.0 and v0.2.1 changes for OpenSearch Minimum distribution through the installer of that release.

### Fixed

- The installed CLI used the OpenSearch Minimum runtime digest recorded in the manifest instead of resolving the recipe tag. Release proof cross-checked native JUnit and the GraphQL record against the healthy container and published image ID, identifying each condition blocking promotion ([#61](https://github.com/rocker-code/m2t/issues/61)).

## 0.2.1 — 2026-11-30

Versioned images were published but installer validation did not finish and `latest` remained on v0.1.0. Includes v0.2.0 changes below.

### Fixed

- OpenSearch Minimum publication recognized Buildx SBOM and provenance in both single-platform and per-platform formats while validating the Linux amd64 manifest ([#61](https://github.com/rocker-code/m2t/issues/61)).

## 0.2.0 — 2026-11-30

The tag was created but image publication did not finish. v0.2.1 includes these changes.

### Changed

- Integration and GraphQL sandboxes adopted OpenSearch Minimum 3.10.0 on Linux amd64 Docker, with 128 MiB heap configurable through `M2T_SEARCH_HEAP`. For legacy sandboxes, use a new selection or explicitly recreate a disposable one; startup preserves existing environments ([#61](https://github.com/rocker-code/m2t/issues/61)).

### Fixed

- GraphQL prepared real-time catalog, inventory and search indexers to find native fixture products. Old baselines and interrupted mode changes required resetting the selected GraphQL sandbox ([#60](https://github.com/rocker-code/m2t/issues/60)).

## 0.1.0 — 2026-11-26

First versioned M2T release.

### Added

- Persistent worktree and job environments with reusable prepared vendor, shared durable MariaDB, isolated databases and accounts, and separate installation, upgrade, DI and indexing checks ([#45](https://github.com/rocker-code/m2t/issues/45)).
- `m2t db:sql` ran literal or stdin SQL against the existing worktree-selected sandbox database with XML on stdout, shared locking, a restricted account and conservative GraphQL recovery ([#47](https://github.com/rocker-code/m2t/issues/47)).
- `m2t exec -- php -v` ran directly in the runner even outside Composer projects, skipping code copies and vendor preparation. Explicit selectors and access flags retained the full flow ([#38](https://github.com/rocker-code/m2t/issues/38)).
- `m2t doctor` provided read-only Docker, Compose, image, Composer credential availability and managed resource diagnostics without disclosing identifiers or secrets or authorizing cleanup ([#37](https://github.com/rocker-code/m2t/issues/37)).

### Changed

- Runner publication moved to tested `v*` tag pushes only. At this release every publication updated `latest`, including prereleases. Main pushes and manual runs stopped publishing images.
- Global installation and update pulled `latest`, selected CLI, scripts and skill by the image-declared commit and pinned the runner by digest. Unreleased main commits stayed out; pull failure or invalid metadata preserved the active version.
- `exec`, `unit`, integration and GraphQL reused valid preparation without reinstalling dependencies each time. SQL checked ownership and grants without repair. `down` required confirmation or `--yes`, offered `--dry-run` and preserved shared data. `reset --scope vendor` forced explicit dependency refresh. The new format avoided silent adoption of legacy caches ([#45](https://github.com/rocker-code/m2t/issues/45)).
- README focused on installation, update and first use. The verified private Wiki held the complete reference including sandbox SQL and operational limits ([#32](https://github.com/rocker-code/m2t/issues/32)).
- `m2t test`, `graphql`, `unit`, `exec` and manifest runs returned bounded summaries or errors without streaming operational output. Persistent private logs retained full diagnostics. Failures identified stage, code and log availability while preserving reports and functional exit codes ([#46](https://github.com/rocker-code/m2t/issues/46)).
- Vendor operations began requiring host Python 3 and readable JSON at `$HOME/.composer/auth.json` even on cache hits. `COMPOSER_AUTH` and `M2T_COMPOSER_AUTH_FILE` ceased supplying credentials. The fixed file was required before updating for vendor use; independent commands remained exempt ([#35](https://github.com/rocker-code/m2t/issues/35)).
- The agent testing skill switched to global `m2t` and public diagnostics without skill script fallback or manual Docker cleanup. Earlier installations needed an explicit update for the new guidance ([#39](https://github.com/rocker-code/m2t/issues/39)).

### Fixed

- `m2t doctor` distinguished active, stopped and potentially residual resources, identified uncertainty through private-safe references and separated global diagnostics from the selected worktree without authorizing cleanup ([#52](https://github.com/rocker-code/m2t/issues/52)).
- `m2t exec` cleaned verified temporary resources on interruption and attempted recovery of proven orphan volumes on the next execution while preserving caches and ambiguous or busy resources ([#36](https://github.com/rocker-code/m2t/issues/36)).
