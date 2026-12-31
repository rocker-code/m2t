# Configuration

## Project and paths

Use the [agent setup prompt](https://github.com/rocker-code/m2t/wiki/Agents#configure-a-project) when available or follow these steps manually. Confirm the intended worktree and allow Docker image preparation, including possible downloads. Preserve unrelated changes. On first setup M2T discovers one application at `.`, `src/` or a nested path by `composer.json`, `bin/magento` and `app/bootstrap.php`. If there are several, choose before writing, e.g. `m2t init --magento-root backend/magento --json`. Stay inside the project, avoiding symlinks and nested checkouts.

Compare the stock names below with any custom `.xml` or `.xml.dist` files in each suite. Resolve competing choices before initialization. Confirm custom GraphQL intent explicitly: the API directory can contain other suites. Keep existing selections, including defaults in sparse settings. If the nearest config is invalid, review the correction before editing it; never bypass it by initializing elsewhere.

On `project_not_initialized` (78), obtain permission to create files, then run `m2t init --json`. Review the only two generated files before tracking: `.m2t/templates/env.php.template` and `.m2t/config.json`. The latter records suite settings even for absent suites:

```json
{
  "version": 1,
  "magento_root": "src",
  "unit": { "phpunit": "phpunit.xml.dist" },
  "integration": {
    "phpunit": "phpunit.xml.dist",
    "install_config": "etc/install-config-mysql.php.dist"
  },
  "graphql": {
    "phpunit": "phpunit_graphql.xml.dist",
    "install_config": "config/install-config-mysql.php.dist",
    "dump": "db/dump.sql",
    "env_template": ".m2t/templates/env.php.template"
  }
}
```

Only `version` is required. Omitted fields use these defaults. Use UTF-8 JSON up to 64 KiB with unique, recognized fields. See also [optional Git settings](https://github.com/rocker-code/m2t/blob/main/docs/git/README.md).

On first setup select reviewed XML names with `--unit-config`, `--integration-config` and `--graphql-config`, e.g. `m2t init --integration-config custom.xml --json`. Repeat initialization preserves selections. Edit the JSON with permission to change them. For one `unit` or `test` run, use `--config`; for `graphql` this must match `graphql.phpunit`.

JSON v1 `created` and `preserved` distinguish new and existing files. Inspect `capabilities.<suite>.missing`: `configured` reports presence only. Run tests separately. The project supplies a synthetic dump compatible with the fixed test key. Missing dump affects only GraphQL; restore a missing reviewed template without printing the key.

* Project: search from `--worktree` or the current directory to the Git root. The first `.m2t/config.json` wins even when invalid. Outside Git check only the starting directory. Resolve `magento_root` (`src`, `.` or `backend/magento`), dump and environment template from the project. E2E reads only the Git root configuration.
* Magento: test paths like `app/code/Vendor/Module/Test/Unit` always start here, even inside a module.
* Suite: resolve `phpunit` and `install_config` under `dev/tests/unit`, `dev/tests/integration` or `dev/tests/api-functional`. Example: `src/dev/tests/integration/etc/install-config-mysql.php.dist`.

Use relative paths without `..`, symlinks, other checkouts or runtime files. Select `.xml` or `.xml.dist`, `.php.dist`, `.sql` and `.php.template` inputs. Exclude development credentials.

## Project recovery

Even with missing XML or dump, use the same project, scope and token. For `site/backend/magento` configured under `site/.m2t`:

```sh
m2t --worktree site down --scope graphql --sandbox-id review --dry-run
m2t --worktree site db:sql --scope graphql --sandbox-id review 'SELECT 1'
# Only with permission to discard this environment:
m2t --worktree site reset --scope graphql --sandbox-id review
```

Verify absolute `worktree` and `scope=graphql job=review` in preview. SQL needs an existing database and marks GraphQL dirty. Use `--scope integration` without a token for integration. GraphQL tokens use 1–128 ASCII letters, digits, dots, underscores or dashes, starting with a letter or digit. On 73 wait for release and retry the same selection.

## Environment

| Variable | Default and purpose |
| --- | --- |
| `M2T_RUNNER_IMAGE` | Overrides installed immutable digest, local source build or legacy skill `:main` reference. |
| `M2T_OPCACHE_CLI` | `1`; use `0` for diagnosis. |
| `M2T_PHP_MEMORY_LIMIT` | Integration PHP limit `4G`; `-1` unlimited. |
| `M2T_STARTUP_TIMEOUT` | Positive service readiness timeout, 180 seconds. |
| `M2T_DB_IMAGE` | `mariadb:11.4`; preserve compatible shared storage. |
| `M2T_AMQP_IMAGE` | `rabbitmq:3.13-alpine`. |
| `M2T_SEARCH_HEAP` | `128m` for initial and maximum Minimum heap on a new selection. |
| `XDG_STATE_HOME` | `~/.local/state`; private state lives under `m2t/`. |

The durable shared database does not use legacy `M2T_DB_TMPFS_SIZE`. Never switch database versions over an existing volume.
