# E2E Magento API for agents

M2T prepares the backend. A separate project executor runs mobile or other client tests. Keep the same host, user, state directory, daemon and Git worktree across sessions. Identity includes Git common directory, canonical path, scope and explicit ID (`[A-Za-z0-9][A-Za-z0-9_.-]{0,127}`). No default ID or adapter.

Use Linux amd64, local Docker Engine 28+ over Unix socket, Compose v2 with `start --wait`, Python 3, Git, tar and matching runner and CLI. Preconfigure `$HOME/.composer/auth.json` for the ephemeral builder. Any local user can reach loopback: use reviewed code and synthetic data on a trusted host. No tunnel or remote device support. A dynamic `127.0.0.1` TCP relay forwards to internal PHP. Magento does not listen on the shared database network. Minimum, Valkey and RabbitMQ are private and dedicated.

## Application selection

Use the public `m2t` on PATH, the same absolute Git worktree (`$project`),
executor state and local host throughout. Even from a module, E2E reads only
the top-level `.m2t/config.json` for that worktree. An explicit `magento_root`
takes precedence over `src/`. E2E needs no `init`, PHPUnit or functional GraphQL fixtures.

| Worktree settings | Committed Magento application |
|---|---|
| File absent or `{"version":1}` | `src/` |
| `{"version":1,"magento_root":"."}` | Git root |
| `{"version":1,"magento_root":"shop/web"}` | `shop/web/` |

Keep `--worktree` pointed at the Git root in every example. Invalid settings
or a missing installation fail with `invalid_config` (78), without fallback.
Use a reviewed `.m2t/e2e/NAME/adapter.json` at the Git root.
Scenario paths such as `scenarios/catalog.php` start at the adapter directory.
`demo` uses `fresh`. In `dump` mode, both `docker/db/dump.sql`
and the template are Git-relative. A template inside Magento is
`src/app/etc/env.php.template`, `app/etc/env.php.template` or
`shop/web/app/etc/env.php.template` for the three layouts above.
Read the project’s adapter names and scenario keys. Use only approved synthetic
data. Never invent missing inputs, edit files to recover, inspect Docker, read
successful logs, expose the endpoint outside loopback or use global cleanup.
`up` requires configured Composer credentials even for compatible reuse.

## Versioned adapter

```json
{
  "version": 1,
  "install": {"mode": "fresh"},
  "config": {"locale": "en_US", "currency": "USD", "timezone": "UTC"},
  "scenarios": {"catalog": "scenarios/catalog.php"}
}
```

All four fields are required. No duplicate keys, commands, services or credentials. Adapter, scenario and script base names match `[a-z][a-z0-9_-]{0,63}`. Declare at least one scenario with PHP directly under `scenarios/`. The selected script runs once unprivileged from `/app/src` using `require 'app/bootstrap.php'`. Return zero after writing data. Wait for indexing and HTTP proof. Scenarios can be destructive; consider authorized reset before reseeding.

`fresh` uses `setup:install`. For import, configuration and upgrade replace `install` with:

```json
{"mode":"dump","dump":"docker/db/dump.sql","template":"src/app/etc/env.php.template"}
```

Use Git-relative subdirectories with ASCII letters, digits, `_` or `-` and filenames ending in `.sql` and `env.php.template`. `.m2t/e2e/demo/scenarios/catalog.php` stays in place for all layouts. Only dump mode receives those extra files. Follow `render_env` in `runner/bin/m2t-graphql` with a compatible test-only key. The runner controls restricted connections, URLs, storage, search prefix, cache, queues and sessions. Exclude real data, external integrations, secrets and conflicting store overrides. Supported settings: `en_US` or `pt_BR`, `USD` or `BRL`, `UTC`, `America/Sao_Paulo` or `America/New_York`. See [fixtures](https://github.com/rocker-code/m2t/tree/main/tests/fixtures/e2e).

Commit nonempty `composer.json`, `composer.lock`, `app/bootstrap.php`, `bin/magento` and `pub/index.php`. The private copy includes tracked application inputs and selected adapter scripts, excluding other installations, nested checkouts, other adapters, vendor, runtime, `.git`, `env.php`, `.env`, `auth.json`, `generated/`, `var/`, media and generated static files. Avoid links, absolute paths, uncommitted changes and outside dependencies. Keep a fixed revision.

## Local cycle

Individual actions below assume the committed demo adapter, `jq`, `curl` and permission to seed. Stop before destructive actions until approved.

```sh
set -eu
project=/path/to/demo
id=suite-a
api() { m2t --worktree "$project" e2e "$@" --sandbox-id "$id" --json; }
ready() {
  jq -er --arg id "$id" 'select(.version==1 and .sandbox_id==$id and .adapter=="demo"
    and .result=="ok" and .exit_code==0 and .state=="ready"
    and .base_url!=null and .graphql_url!=null) | .graphql_url'
}
reply=$(api up --adapter demo --timeout 900)
url=$(echo "$reply" | ready)
reply=$(api seed --scenario catalog)
test "$url" = "$(echo "$reply" | ready)"
data=$(curl --noproxy '*' -fsS --max-time 30 -H 'Content-Type: application/json' \
  --data '{"query":"{products(filter:{sku:{eq:\"demo-70\"}}){items{sku}}}"}' "$url")
echo "$data" | jq -e 'has("errors") == false and .data.products.items[0].sku=="demo-70"'
reply=$(api status)
test "$url" = "$(echo "$reply" | ready)"
api down --dry-run
```

`up` verifies a `storeConfig { store_code }` POST through the published URL. Default timeout 900 seconds, range 1–3600. Compatible reuse preserves port, session and data. `reset` restores installed SQL and files, clears transient state and rebuilds indexes. `--json` returns v1 `action`, `sandbox_id`, `adapter`, `state`, `result`, `base_url`, `graphql_url`, `exit_code`, `error_code` and `guidance`. Unverified URLs are null. Preserve bounded stderr and any indicated private failure log.

## Handoff and recovery

```sh
m2t --worktree "$project" e2e up --adapter demo --sandbox-id "$id" --timeout 900 --json
m2t --worktree "$project" e2e seed --scenario catalog --sandbox-id "$id" --json
m2t --worktree "$project" e2e status --sandbox-id "$id" --json
m2t --worktree "$project" e2e reset --sandbox-id "$id" --json
m2t --worktree "$project" e2e down --sandbox-id "$id" --dry-run --json
m2t --worktree "$project" e2e down --sandbox-id "$id" --yes --json
```

These are individual actions. Choose a unique ID for a new run. `up` waits
for the host probe. Check process exit 0, `version:1`, `exit_code:0`, correct
action, adapter and sandbox_id, `result:ok`, `state:ready` and both URLs before
passing `graphql_url` or `base_url` as data to the consumer's executor.
Report its outcome separately. Seed once when required. Hand off the exact
worktree and ID. On resume use **one** `e2e status` by ID: reuse ready data
without reseeding, leave preparing to the owner, and treat stopped as absent.
Compatible up retains mutations. Reset only with discard authorization, then
seed again if needed. Preview and confirm down only for a finished, owned ID.

On timeout, failed state, missing URLs or any error, withhold both URLs.
Report the exit status, `error_code` and English `guidance`. Never poll or
retry blindly. For `invalid_config` (78), ask the owner to check the top-level
settings and application. For `unexpected` (78), `busy` (73) or `ownership`
(78), preserve busy or ambiguous targets and escalate to the operator.

Changing `magento_root` leaves the original ID and data in place. On
`incompatible` (78), the owner can restore the original selection for reuse.
For the new selection, use a fresh ID, for example:

```sh
m2t --worktree "$project" e2e up --adapter demo --sandbox-id suite-b --json
```

Never use `reset` to switch applications. It discards changes within the same
installation. A failed seed/reset needs authorized reset with a verified
baseline or exact retirement. For retirement, preview the **original** ID:

```sh
m2t --worktree "$project" e2e down --sandbox-id suite-a --dry-run --json
```

`preview` can accompany an input error (`incompatible` or `invalid_config`).
Check the worktree, ID, containers and database. The preview grants no consent.
Only after explicit authorization for that verified target, retire it with
`m2t --worktree "$project" e2e down --sandbox-id suite-a --yes --json`.
Confirm `stopped`. Retirement remains possible with invalid settings.

Other failures: correct `usage` (64) or `worktree` (65); retain ID and diagnose `timeout`, `readiness` or `seed_failed` (69). Check `vendor` (70) and `platform` (76) prerequisites. For `adapter`, `unknown_scenario` or `recovery_required` (78), check inputs and baseline before recovery. For `interrupted` (128 + signal), check the original ID.

## CI

The [opt-in workflow](https://github.com/rocker-code/m2t/blob/main/.github/workflows/e2e-consumer-example.yml) uses reviewed main, a fixed fixture revision, synthetic data and an ID per run/job/attempt. Configure read-only `M2T_BENCHMARK_TOKEN` and `COMPOSER_AUTH` on a disposable private runner. The finalizer attempts exact retirement even after client failure and reports its own failure. Keep logs, credentials and state private. After runner loss, verify ownership and inactivity, resume with the same selection and status, then preview and authorize exact teardown. Preserve uncertain targets.
