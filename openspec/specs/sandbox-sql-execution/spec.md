# sandbox-sql-execution Specification

## Purpose
Allows operators and agents to run literal SQL against an existing isolated Magento test database selected by worktree and sandbox identity, without exposing database credentials or confusing requested result rows with operational output.

## Requirements

### Requirement: Explicit sandbox SQL selection
`m2t db:sql` SHALL target the selected worktree's existing owned integration database by default, or its existing owned GraphQL functional database when `--scope graphql` is supplied. It SHALL accept the existing `--sandbox-id` identity only for GraphQL scope and SHALL never infer a target from recency, Docker listing order or unrelated environments. Selection SHALL verify the full environment identity, host ownership record and shared-server ownership catalog before using the logical database.

#### Scenario: Default and explicit worktree
- **WHEN** the caller invokes `db:sql` from a Magento worktree or uses global `--worktree` from elsewhere
- **THEN** the target is that worktree's exact owned integration database on the compatible shared MariaDB service, not a fixed database name or a per-scope database container

#### Scenario: Functional sandbox identity
- **WHEN** the caller selects `--scope graphql` with an optional valid `--sandbox-id`
- **THEN** the target is that worktree's exact owned GraphQL database and restricted account; absent `--sandbox-id` selects the default/empty-token environment

#### Scenario: Ambiguous or invalid selection
- **WHEN** a selector is invalid, `--sandbox-id` is used without GraphQL scope, ownership records disagree or the requested identity cannot be verified
- **THEN** the command fails without querying another database, adopting an existing name or choosing a candidate by listing order

### Requirement: Literal argument or stdin execution
The command SHALL accept one SQL argument OR non-interactive standard input containing a SQL script, including SELECT, DML and DDL. It SHALL forward the content as SQL without shell evaluation, preserve multiline input and delimiters supported by the database client, and reject missing or conflicting sources.

#### Scenario: Argument and stdin
- **WHEN** SQL is supplied as one quoted argument or piped/redirected on stdin without an argument
- **THEN** the database receives that literal SQL, including quotes, newlines and shell metacharacters, without executing it as a host command

#### Scenario: Invalid input
- **WHEN** both sources are supplied, neither source has SQL, extra positionals/options are supplied, or a zero-length stdin stream is passed
- **THEN** the command returns usage failure before touching the database

### Requirement: Existing isolated database only
`db:sql` SHALL execute caller-supplied SQL exclusively with the selected environment's existing database-scoped account, never root, an administrative fallback or an account with effective privileges beyond the intended database. It SHALL verify infrastructure and exact ownership without starting services, provisioning users/databases, installing/upgrading Magento, importing dumps, building vendor, resetting state or contacting external databases.

#### Scenario: Missing or unavailable target
- **WHEN** shared MariaDB is stopped, unhealthy or incompatible, the database is absent/unreachable, or ownership evidence is missing
- **THEN** SQL fails with useful secret-safe context without starting, provisioning, repairing or substituting a target

#### Scenario: Two independent worktrees
- **WHEN** two worktrees have differing data in their databases on the same shared server
- **THEN** SQL directed at either worktree can read or change only its selected owned database

#### Scenario: Cross-database statement
- **WHEN** SQL uses a qualified name or `USE` to access another scope/job/worktree's database
- **THEN** exact-database grants deny access, the command reports failure and the other database remains unchanged even if earlier statements affected the selected database

#### Scenario: Unexpected database privileges
- **WHEN** the selected account has effective privileges beyond the intended database, including wildcard grants, or only an administrative account can connect
- **THEN** SQL is refused without falling back to administrative credentials

#### Scenario: Private administrative data requested
- **WHEN** caller SQL attempts to access the private ownership catalog or `mysql` database
- **THEN** the scoped account denies access without receiving additional grants, administrative credentials or a privileged execution fallback

### Requirement: Shared exclusive instance lock
SQL execution SHALL hold worktree admission and the selected scope/job's exclusive execution lock across ownership verification, SQL execution and state accounting. It SHALL NOT run concurrently with that environment's tests, preparation, reset, down or cleanup. Independent owned databases SHALL remain independently runnable.

#### Scenario: Busy target
- **WHEN** another operation holds the selected environment's lock and `--no-wait` is selected
- **THEN** no SQL is sent and the command returns busy status 73; otherwise it waits according to the existing policy

#### Scenario: Worktree-wide teardown
- **WHEN** teardown is attempting to acquire exclusive worktree admission while SQL is executing
- **THEN** teardown fails busy before deleting selected resources and SQL retains its exact database/account

### Requirement: Data and operational output separation
SELECT results SHALL be written to stdout in a documented XML result-set representation that distinguishes NULL from text, escapes special characters and preserves UTF-8 values; multiple result sets SHALL remain in source order. Operational diagnostics and bounded summaries SHALL go only to stderr, without coloring, contaminating result rows or reflecting SQL text.

#### Scenario: Rows with special values
- **WHEN** a query returns NULL, the string `NULL`, quotes, tabs, newlines or UTF-8 values
- **THEN** stdout preserves their distinct values and row/column association in the documented representation and stderr contains no SQL result row

#### Scenario: Multiple statements with later error
- **WHEN** a script produces a result set followed by a failing statement
- **THEN** previously emitted result data remains on stdout; stderr reports the failure and does not misrepresent the script as wholly rolled back

### Requirement: Honest effects and recovery state
A GraphQL SQL attempt SHALL invalidate READY before execution, even when a later statement fails or the command is interrupted; it SHALL NOT declare the sandbox clean without existing baseline verification or restore. Integration SQL effects SHALL remain subject to the existing reset/test lifecycle.

#### Scenario: GraphQL mutation or uncertain script
- **WHEN** GraphQL SQL is submitted, including DML, DDL or an unclassified or partially failing script
- **THEN** the functional sandbox is left non-READY until its normal verification or recovery path proves cleanliness

#### Scenario: DDL or partial DML failure
- **WHEN** a multi-statement script changes data/schema and later fails
- **THEN** the command returns failure, warns that earlier effects may persist, and does not promise global rollback or overwrite the baseline

### Requirement: Secret-safe truthful diagnostics
The command SHALL return the SQL client's actual nonzero exit status with bounded stage/target context, without forwarding raw MariaDB/Docker diagnostics that might echo submitted SQL or credentials to stderr or persistent logs.

#### Scenario: Confidential connection details
- **WHEN** the command succeeds or fails
- **THEN** it does not expose credentials, DSNs, auth files or environment dumps in output or diagnostic logs; the documented stdin form avoids placing the SQL text in a shell command argument

#### Scenario: Client error echoes secret SQL
- **WHEN** malformed SQL contains a sentinel secret and the database client includes the failing statement in its raw error
- **THEN** stderr and any retained operational evidence show only bounded safe status/stage/target context, not the sentinel, the SQL fragment or connection credentials; stdout still retains any earlier requested result rows

### Requirement: Isolated read-only SQL admission verification
Before caller SQL, M2T SHALL verify infrastructure, private catalog provenance, full environment/database/account ownership, authentication, effective grants and quiescence. Only the existing isolated ephemeral administrative helper is permitted for fixed trusted read-only metadata queries. The helper SHALL receive no caller SQL. Verification failure SHALL refuse caller SQL without fallback.

#### Scenario: Fixed metadata verification
- **WHEN** the selected existing environment passes admission verification
- **THEN** only fixed trusted metadata queries run in the isolated helper, and caller SQL runs separately using only the existing scoped account

#### Scenario: Unverifiable or pending target
- **WHEN** infrastructure/catalog/ownership evidence is absent or conflicting, authentication/grants changed, an operation is pending or quiescence cannot be verified
- **THEN** caller SQL is refused without starting services, provisioning, repairing, reconciling, changing grants or mutating database, catalog or ownership state

#### Scenario: Continuously locked verification and execution
- **WHEN** metadata verification, caller SQL and state accounting occur
- **THEN** worktree admission and the selected scope/job's exclusive execution lock remain continuously held across all three, with no release/reacquire gap

### Requirement: SQL verifier authority confinement
Administrative verification SHALL NOT expose credentials, client/configuration, catalog contents or ownership secrets to the scoped SQL client, persistent runtimes, output or logs. It SHALL NOT start services, provision, repair, reconcile, change grants or mutate database, catalog or ownership state. A read-only helper filesystem SHALL NOT substitute for fixed-query and authority isolation.

#### Scenario: Verifier confidentiality on success and failure
- **WHEN** internal verification succeeds or fails, including a native administrative diagnostic containing sensitive metadata
- **THEN** no administrative configuration, credential, catalog content or ownership secret reaches the scoped client, runtimes, output or logs; only bounded secret-safe failure context is reported

#### Scenario: Caller input cannot select administrative queries
- **WHEN** supplied SQL contains administrative statements, client commands or malformed input
- **THEN** none of those bytes reaches the verifier or selects its queries, no verification performs database/catalog/ownership repair or mutation, and caller SQL has only the scoped account's existing authority
