# SQL in an existing sandbox

`m2t db:sql 'SELECT COUNT(*) FROM catalog_product_entity'` reads the existing
worktree integration database; `m2t --worktree /path/to/worktree db:sql --scope
graphql --sandbox-id job-1 'SELECT 1'` selects an existing functional token.
Without the token, GraphQL uses its default functional instance. Use
`m2t db:sql < query.sql` for sensitive SQL (argv may enter shell history).
MariaDB XML includes the query in the `statement` attribute of stdout; stdin
does not hide that requested output. Protect or redirect stdout accordingly.
One literal argument or non-interactive stdin is required, never both.
Results are MariaDB XML result sets on stdout (SQL NULL has `xsi:nil="true"`,
distinct from text `NULL`); bounded operational status alone is on stderr.
Caller SQL uses only the selected environment's existing database-scoped account,
never root or an administrative fallback. On v2 shared MariaDB, a separate
isolated ephemeral helper performs only fixed trusted read-only metadata
verification of private catalog/full ownership/authentication/grants/quiescence;
no caller SQL enters it or receives its credentials/configuration/catalog data.
Missing/conflicting or pending state refuses SQL without startup, provisioning,
repair, reconciliation or grant changes. Admission and the selected scope lock
remain held through verification, execution and accounting. `--no-wait` returns
busy status 73. Read-only status/doctor observations are not this SQL admission.
Failed SQL returns the client's status without echoing raw diagnostics or
retaining a SQL log; earlier DML/DDL may persist. Integration reset may discard
manual changes. GraphQL SQL marks READY state DIRTY *before* sending even
SELECT, so normal `m2t graphql` verification/recovery is required afterwards.

```sh
m2t --worktree /path/to/worktree db:sql -- 'SELECT 1'
m2t db:sql < query.sql
m2t --worktree /path/to/worktree db:sql --scope graphql --sandbox-id job-1 'SELECT 1'
```

`--sandbox-id` requires `--scope graphql`. Use `--` before SQL that might look like an option. Never infer the target from the last test. Treat writes as potentially persistent even on failure; there is no automatic rollback.
