# Implementation evidence — issue #47

> Project names, local paths and test identifiers are anonymized where applicable.

Proposal pinned at `f1f39d586f646a4ec6d1588ccc25890568d07e0c`; base
`04f027277e127890beb4058817b6d0634ce67645`. This is manual
requirement-to-code-to-test verification: the installed OpenSpec CLI has
`validate` and `archive`, but no implementation `verify` subcommand.

| Obligation | Implementation | Proof |
| --- | --- | --- |
| Selection, literals, lock, absence and privilege drift | `cmd_db_sql.sh`, `cli.sh` | `tests/cli/db-sql.bats` (10 cases), `graphql-identity.bats`, `lock.bats`, `help.bats`; real two-worktree MariaDB fixture |
| XML, NULL, UTF-8, escapes, control bytes, multiple statements, partial effects and cross-database denial | `cmd_db_sql.sh` | `bash tests/live/db-sql.sh` against independently owned MariaDB 11.4 containers, separate target databases plus a forbidden second schema |
| No SQL/credential diagnostics or retained SQL logs | `cmd_db_sql.sh` | Stubbed and real sentinel-secret failures: stderr contains no sentinel, stdout preserves earlier result, no sentinel in M2T state; Docker SQL argv contains only fixed probes, input flows via stdin |
| GraphQL DIRTY before SQL and normal recovery | `cmd_db_sql.sh` | Stub READY/failure/interrupt cases and real detached consumer proof detailed below; baseline bytes never written by `db:sql` |
| Public interface and help | `cli.sh`, `README.md`, `SKILL.md` | Focused help and routing tests; `bin/m2t --help` options match examples |

Preflight: `tests/run.sh` builds `m2t-runner:dev` and `m2t-test:dev`;
the Bats Docker stub runs with a fake worktree under test-local state.
The live integration fixture provisions only two uniquely named and labeled
MariaDB 11.4 containers on `--network none` with tmpfs databases and private
worktree/state paths. Fixture setup alone uses the fixed test root password;
the CLI only uses `magento`, whose effective grants were confirmed limited to
`magento_integration_tests.*`. Qualified and `USE`-selected UPDATE/CREATE
attempts failed without changing the forbidden schema; extra grants caused
pre-execution refusal. The script checks exact `m2t.fixture` labels before
removing its containers. SQL stdout uses the MariaDB XML `statement` attribute,
which can include SQL text: stdin protects argv/history, not requested stdout.

Functional proof used a **new detached, disposable** consumer checkout at
`7ad60f81b5b5d1f3bf3162f83aa521f7e537c291`, not its modified primary
checkout. Committed `docker/db/dump.sql`, `src/app/etc/env.php.template`,
`src/dev/tests/api-functional/phpunit-rancho-graphql.xml.dist` and
`src/dev/tests/api-functional/config/install-config-mysql.php.dist` were
checked before setup. Composer lock SHA256:
`33ebf631dc3067d0920871a4abe17cc946bfab562fdc6b72b8a2e4f412d4e7f9`;
the runner image was `m2t-runner:dev` with ID
`sha256:151133cee8c629aa134b77b4018ec0c16873448fe77992a3dd8a1573f56a7f1d`.
Before setup, a read-only Docker mount of this checkout was verified against
the committed dump, template and lockfile. The unique token
`issue47-proof-20261117` had no existing container/volume; labels of all six
resulting containers and the runner's `/src` read-only mount matched the
checkout. The normal `m2t graphql --adapter rancho --sandbox-id
issue47-proof-20261117
app/code/Vendor/ModuleGraphQl/Test/ApiFunctional/GraphQl/SchemaTest.php`
passed three times (10 tests each, run IDs
`run-20261117T011833Z-46912fd5`,
`run-20261117T012710Z-0b6d2ec3`,
`run-20261117T012851Z-179dd7e7`). Between runs, `db:sql` SELECT
changed READY to DIRTY; the next run recovered READY. A second SQL script
created a table, inserted 47, emitted a SELECT row and failed with status 1
on sentinel-secret SQL; stderr had no sentinel and warned partial effects.
Before recovery the table held 47 and phase was DIRTY; afterwards phase
was READY and the table was absent. The selected instance was removed with
`m2t down --scope graphql --sandbox-id issue47-proof-20261117`; label-filtered
container/network/volume checks were empty and the clean detached checkout
was removed non-forcibly. Shared vendor cache follows existing M2T retention.

Focused command: `tests/run.sh tests/cli/db-sql.bats
tests/cli/graphql-identity.bats tests/cli/lock.bats tests/cli/help.bats` —
PASS 32/32 after updates. Preliminary `tests/run.sh` — PASS 302/302
including all ten new focused cases. `docker run --rm -v "$PWD:/mnt:ro"
koalaman/shellcheck:stable -x -e SC2034 ...` and `bash -n` — PASS (SC2034
suppressed only for existing sourced globals in `cli.sh`).
`openspec validate worktree-sandbox-db-sql --strict` — PASS.
The exact clean-HEAD final suite and hosted PR checks remain pending until
commit/PR; local runs do not stand in for hosted checks.
