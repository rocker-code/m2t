# M2T quickstart

Run Magento unit, integration and GraphQL tests in Docker without host PHP or Composer. Integration and GraphQL use separate worktree sandboxes. Generic PHP tools support other layouts too.

## Install and update

**Public installer pending validation.** At the #98 review GitHub Latest (`v0.2.2`) had no package or release metadata. Default install and update will fail until a compatible stable release exists. Anonymous stable installation and update still need verification.

Use Linux amd64, Bash, Python 3, Git, curl, `flock` and coreutils. Catalog installation and updates need no Docker or project. Runtime commands require Docker Engine access and Compose v2 and fetch missing images on use. Historic pins such as `0.3.0-rc.4` still pull both images during setup. Public distribution requires no GitHub CLI, token, registry login or Composer credentials.

For OpenCode or Codex use the [setup prompts](https://github.com/rocker-code/m2t/blob/main/README.md#getting-started). Inspect `command -v m2t` and `$HOME/.local/bin/m2t` first. Report an existing version without updating; ask before installing if absent. Only update on request and report both versions.

Install from the terminal:

```sh
curl -fsSL https://m2t.run/install.sh | sh
```

Update manually:

```sh
curl -fsSL https://m2t.run/update.sh | sh
```

Without `pipefail` an empty transfer can exit zero. Require successful exit, a fresh `m2t: install complete` or `m2t: update complete` and working `m2t --help`. Both paths must resolve to `skills/m2t-integration-tests/scripts/m2t` under `${XDG_DATA_HOME:-$HOME/.local/share}/m2t/active`. Match its `manifest.json` version and revision to the message and expected release. Stop for recovery on conflicts, broken links or unknown versions. If confirmation is missing, check availability and use the verified download. Start a new agent session. Magento setup and a first existing unit test are optional; obtain permission before creating project files.

For the [CI example](wiki/CI.md) use the [verified download](installation-global.md#verified-download-before-execution) with `--version 0.3.0-rc.4`. This experimental prerelease is for disposable development and test environments with trusted code and dependencies.

## Sandbox search

`m2t test` and `m2t graphql` start private OpenSearch Minimum 3.10.0 nodes as needed without publishing ports. Defaults: 128 MiB heap and two CPUs. Set `M2T_SEARCH_HEAP` for both heap bounds on a new selection. Unset obsolete `M2T_SEARCH_IMAGE` and `M2T_SEARCH_PROFILE`. Minimum lacks Security and other Full plugins; extensions requiring them are unsupported. Check platform, supplied image and service diagnostics on failure. Existing Full data stays intact; use a fresh selection or [retire the disposable sandbox](installation-global.md#retire-full-sandboxes).

## First test

Before vendor operations, even on cache hits, provide host Python 3 and readable JSON in `$HOME/.composer/auth.json`. Keep credentials out of projects and avoid overrides. Replace illustrative paths with existing tests relative to `magento_root` in `.m2t/config.json`. Check suite capabilities before running:

```sh
cd /path/to/worktree
m2t exec -- php -v
# Initial adoption only, with permission to create files:
m2t init --json
m2t unit app/code/Vendor/Module/Test/Unit
m2t test app/code/Vendor/Module/Test/Integration --filter ExampleTest
m2t runs --limit 5
m2t status
m2t down --scope integration --dry-run
```

Allow time for images, vendor and services. Suite configuration controls cleanup and reinstallation. Check the terminal summary and native PHPUnit result; use `m2t runs show <id> --json` for integration details and bounded private logs for diagnosis.

`init` creates only `.m2t/config.json` and `.m2t/templates/env.php.template`. For GraphQL, review and track both with permission, along with the selected XML and installation config under `dev/tests/api-functional` and a compatible synthetic dump using the fixed test key. Unset `M2T_GRAPHQL_ADAPTER`.

### Init results

Init requires Docker and an exact version in the selected application's Composer
metadata. [Policy revision 2](../skills/m2t-integration-tests/compatibility.md)
matches `2.4.7`, `2.4.8` or `2.4.9`, plain or with a valid `-pN` suffix.
With `2.4.8-p4` under `src/`, `m2t init` prints `Magento: src` and
`Magento 2.4.8-p4 · m248`. M2T 0.4.3 accepts only its exact fixtures.
Existing v1 files need no migration. Init checks
the runner even if no suite is available. Integration or GraphQL adds MariaDB,
OpenSearch Minimum and RabbitMQ; GraphQL also adds Valkey. A planned template
counts toward availability. No containers start. Repeat `m2t init` to inspect
the selection after a branch change. Suites also resolve it on each invocation.

The JSON v1 envelope adds `runtime`. Allow extra fields when parsing v1.
Before resolution it is null. Otherwise `magento` and `profile` identify the
selection, and `pulled`, `built` and `reused` are disjoint nonnegative counts
of unique verified images. Source checkouts build selected M2T candidates.
On failure counts describe completed work only. Exit 0 confirms verified images;
`capabilities` reports file presence. Neither proves that tests pass.

Observed `m2t init --json` with a staged package and cached runner (exit 0):

```json
{
  "version": 1, "action": "init", "result": "success", "magento_root": ".",
  "created": [".m2t/templates/env.php.template", ".m2t/config.json"],
  "preserved": ["dev/tests/unit/phpunit.xml.dist"],
  "runtime": {"magento": "2.4.8-p5", "profile": "m248", "pulled": 0, "built": 0, "reused": 1},
  "capabilities": {
    "unit": {"configured": true, "missing": []},
    "integration": {"configured": false, "missing": ["dev/tests/integration/phpunit.xml.dist", "dev/tests/integration/etc/install-config-mysql.php.dist"]},
    "graphql": {"configured": false, "missing": ["dev/tests/api-functional/phpunit_graphql.xml.dist", "dev/tests/api-functional/config/install-config-mysql.php.dist", "db/dump.sql"]}
  },
  "exit_code": 0, "error_code": null,
  "guidance": "Review and version test files. Check missing inputs before execution."
}
```

Unlisted base such as `2.4.80` (exit 78, before suite file inspection):

```json
{
  "version": 1, "action": "init", "result": "failure", "magento_root": ".",
  "created": [], "preserved": [], "runtime": null,
  "capabilities": {
    "unit": {"configured": false, "missing": []},
    "integration": {"configured": false, "missing": []},
    "graphql": {"configured": false, "missing": []}
  },
  "exit_code": 78, "error_code": "unsupported_version",
  "guidance": "Check the supported Magento bases in M2T compatibility.json."
}
```

Invalid arguments exit 64 and an invalid worktree exits 65. Setup errors exit
78. Resolve `ambiguous_magento_root` with `--magento-root`. Check `guidance` for
`docker_unavailable`, `invalid_catalog`, `image_lock_failed`, `download_failed`,
`build_failed`, `image_mismatch` or `init_failed`. Correct the cause and retry;
verified progress survives. Never substitute a mutable image tag.

For execution callers, `scripts/lib/project_images.py` in the skill exposes
`resolve_and_prepare(project, app, suites)` for a canonical project path, selected
relative application and validated suite names. It returns the current selection,
role records (`ref`, `platform`, immutable local `id`) and counts. Resolve again
at each use. Keep these records out of project configuration.

```sh
m2t graphql app/code/Vendor/Module/Test/ApiFunctional/GraphQl/AddToCartTest.php
m2t down --scope graphql --dry-run
```

After approval repeat the selected preview without `--dry-run` and confirm (`--yes` without a TTY). Unscoped `down` covers this worktree's tool, unit, integration and GraphQL environments. Shared vendor cache survives. Review [PHP tools and hooks](wiki/PHP-tools-and-hooks.md) before granting `exec --write` or `--git`.

See the [Wiki index](wiki/Home.md), [daily use and batches](wiki/Daily-use.md), [SQL](wiki/SQL-in-the-sandbox.md), [GraphQL](wiki/GraphQL.md), [commands](wiki/Commands.md), [configuration](wiki/Configuration.md), [troubleshooting](wiki/Troubleshooting.md), [agent skill](../skills/m2t-integration-tests/SKILL.md) and [development](wiki/Development.md).
