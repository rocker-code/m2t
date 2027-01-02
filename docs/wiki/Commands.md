# Command reference

Use `m2t [--worktree <path>] <command> [options]`. `m2t --help` shows the installed contract. The following signatures describe the reviewed checkout:

```text
  init [--magento-root <directory>] [--unit-config <xml>] [--integration-config <xml>]
       [--graphql-config <xml>] [--json]
  test [--no-wait] [--config <file>] [--junit <path>] [--timings <path>] [--test-memory] <path>... [phpunit options]
  test --manifest <json> [--resume <batch-id>] [--no-wait] [--tag key=value]
  unit [--config <file>] [--junit <host-path>] <Magento-relative-path>... [PHPUnit options]
  static [--testsuite <name>] [--junit <new-host-file>] <Magento-relative-file.php>
  rest <test-path> [--filter <method>] [--resource <acl-id>] [--junit <new-host-file>]
  soap <test-path> [--filter <method>] [--resource <acl-id>] [--junit <new-host-file>]
  functional <target> [--junit <new-host-file>]
  exec [--composer-dir <relative-dir>] [--write] [--git] [--require-coverage-driver] -- <program> [args...]
  git <subcommand> [args...]
  hooks install [--composer-dir <relative-dir>] [--write] [--require-coverage-driver] [--shared]
  hooks uninstall [--shared]
  batches show <batch-id> [--json]
  e2e up --adapter NAME [--timeout SECONDS] --sandbox-id ID [--json]
  e2e status|reset --sandbox-id ID [--json]
  e2e seed --scenario NAME --sandbox-id ID [--json]
  e2e down (--dry-run|--yes) --sandbox-id ID [--json]
  graphql [--sandbox-id <token>] [--no-wait] [--config <file>]
          [--junit <path>] [--timings <path>] <path>... [phpunit options]
  db:sql [--scope integration|graphql] [--sandbox-id <token>] [--no-wait] [--] [<SQL>]
  down [--scope integration|graphql] [--sandbox-id <token>] [--dry-run|--yes]
  reset [--scope integration|graphql|vendor] [--sandbox-id <token>]
  status    Read-only legacy/runtime inventory plus private v2 database/phase/deletion state.
  doctor    Read-only prerequisites and conservative managed-resource diagnosis.
  logs [<id>] [--tail N] [-f|--follow]
  runs [--json] [--limit N] [--tag key=value]
  runs show <id> [--json]
  runs export <id> <dest-dir> [--include-reports] [--include-logs]
  runs verify <id|dir>
  runs fingerprint [--json] [--run <id>]
  gc selected [--remove-exec <exec-id>] [--stop-search <run-id>] (--dry-run|--yes) [--json]
  gc [--idle <duration>] | gc --runs-older-than <duration>
  help      Show this help.
```

* [Initialize](https://github.com/rocker-code/m2t/wiki/Configuration) only with permission. Choose paths relative to `magento_root`; quote globs. [Unit, integration and batches](https://github.com/rocker-code/m2t/wiki/Daily-use) have distinct evidence. `--test-memory` is for standalone integration. For standalone integration and GraphQL, use repeatable `--tag key=value` for supported history tags.
* [GraphQL](https://github.com/rocker-code/m2t/wiki/GraphQL) runs functional tests. [E2E](https://github.com/rocker-code/m2t/wiki/E2E) manages a separate API with a required ID. [SQL](https://github.com/rocker-code/m2t/wiki/SQL-in-the-sandbox) needs an existing database.
* [PHP tools and hooks](https://github.com/rocker-code/m2t/wiki/PHP-tools-and-hooks) explain access flags. [Git](https://github.com/rocker-code/m2t/blob/main/docs/git/README.md) acts on the real checkout.
* `status` and `doctor` inspect without cleanup. [Run history](https://github.com/rocker-code/m2t/wiki/Run-history) covers filters, verification and export.
* [Cleanup](https://github.com/rocker-code/m2t/wiki/Common-workflows): `reset` defaults to integration. Unscoped `down` covers all owned tool/unit/integration/GraphQL environments of the worktree. `--sandbox-id` for either requires GraphQL. Preview first. Use `--yes` only with approval; required without a TTY. `down --no-wait` is accepted as a no-op: admission is already nonblocking.

## Functional

`m2t functional --help` works offline. After `m2t init`, use Linux amd64 Docker
with Compose v2, locked MFTF and Codeception, and the tracked GraphQL install
inputs. Run the supplied guest check or one [supported XML test](Daily-use.md#check-a-storefront-in-a-browser).

```sh
m2t functional M2tStorefrontProductTest --junit "$reports/functional.xml"
```

Choose a new file outside the checkout. Inspect private diagnostics with
`m2t logs <execution-id> --tail 30`. If cleanup fails, retain the execution ID
and job ID and follow [recovery](Daily-use.md#check-a-storefront-in-a-browser).

## SOAP

Run `m2t soap --help` anywhere. After initialization, use a reviewed native test,
the tracked SOAP configuration and a synthetic store. See [Daily use](Daily-use.md#run-a-native-soap-test)
for the permission, private evidence and cleanup requirements.

```sh
m2t soap dev/tests/api-functional/testsuite/Magento/Customer/Api/GroupRepositoryTest.php --filter testCreateGroupSoap --resource Magento_Customer::group
```

## REST

After `m2t init`, run one native Web API test in a disposable private store.
See [Daily use](Daily-use.md#run-a-native-rest-test) for the tracked inputs,
leaf permission and recovery steps. Use `m2t rest --help` without a checkout.

```sh
m2t rest dev/tests/api-functional/testsuite/Magento/Customer/Api/GroupRepositoryTest.php --filter testCreateGroupDuplicateGroupRest --resource Magento_Customer::group
```

## Private logs: summaries first

**Never start `-f` or `--follow` unless the user explicitly asks you to follow
the execution.** Permission to run tests or implement this feature does not
authorize follow. Never fill a wait with `tail -f`, repeated reads, polling
loops or streaming subprocesses. Wait for completion. Do not routinely open
complete successful logs.

- **Agent after failure:** `m2t logs <id> --tail 30` with the reported ID.
  Inspect only the relevant excerpt. Expand it only for a concrete diagnostic
  need. Protect unredacted output; it may contain secrets or control bytes.
- **Operator in another terminal:** `m2t logs -f`. Only this separate reader
  supports streaming. Ctrl+C stops the reader alone (exit 130).

`m2t logs` reads the last 100 lines locally by default. Without an ID it
selects the latest start in the current or selected worktree across `test`,
`graphql`, `unit`, `static`, `rest`, `soap` and `exec`. Unassociated history requires an ID. Keep the
producer's exit status: reading a partial log cannot prove a test outcome.

`--tail 0` skips prior lines. Raw bytes go to stdout; selection details go to stderr. Follow stays with one file until interrupted or access is lost.
