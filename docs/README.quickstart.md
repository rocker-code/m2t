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

```sh
m2t graphql app/code/Vendor/Module/Test/ApiFunctional/GraphQl/AddToCartTest.php
m2t down --scope graphql --dry-run
```

After approval repeat the selected preview without `--dry-run` and confirm (`--yes` without a TTY). Unscoped `down` covers this worktree's tool, unit, integration and GraphQL environments. Shared vendor cache survives. Review [PHP tools and hooks](wiki/PHP-tools-and-hooks.md) before granting `exec --write` or `--git`.

See the [Wiki index](wiki/Home.md), [daily use and batches](wiki/Daily-use.md), [SQL](wiki/SQL-in-the-sandbox.md), [GraphQL](wiki/GraphQL.md), [commands](wiki/Commands.md), [configuration](wiki/Configuration.md), [troubleshooting](wiki/Troubleshooting.md), [agent skill](../skills/m2t-integration-tests/SKILL.md) and [development](wiki/Development.md).
