# Spec Delta

## Purpose

Allows operators and agents to run literal SQL against an existing isolated Magento test database selected by worktree and sandbox identity, without exposing database credentials or confusing requested result rows with operational output.

## ADDED Requirements

### Requirement: Explicit sandbox SQL selection
`m2t db:sql` SHALL target the selected worktree's existing integration database by default, or its existing GraphQL functional database when `--scope graphql` is supplied. It SHALL accept the existing `--sandbox-id` identity only for GraphQL scope and SHALL never infer a target from recency, Docker listing order or unrelated environments.

#### Scenario: Default and explicit worktree
- **WHEN** the caller invokes `db:sql` from a Magento worktree or uses global `--worktree` from elsewhere
- **THEN** the target is that worktree's integration Compose instance and `magento_integration_tests` database

#### Scenario: Functional sandbox identity
- **WHEN** the caller selects `--scope graphql` with an optional valid `--sandbox-id`
- **THEN** the target is that worktree's corresponding GraphQL project and `magento_functional_tests` database; absent `--sandbox-id` selects the existing default/empty-token project

#### Scenario: Ambiguous or invalid selection
- **WHEN** `--sandbox-id` is used without GraphQL scope, a selector is invalid, the worktree cannot be resolved, or the named target cannot be unambiguously verified as owned by the selected worktree and scope
- **THEN** the command fails explicitly without querying another database or choosing a candidate by listing order

### Requirement: Literal argument or stdin execution
The command SHALL accept one SQL argument OR non-interactive standard input containing a SQL script, including SELECT, DML and DDL. It SHALL forward the content as SQL without shell evaluation, preserve multiline input and delimiters supported by the database client, and reject missing or conflicting sources.

#### Scenario: Argument and stdin
- **WHEN** SQL is supplied as one quoted argument or piped/redirected on stdin without an argument
- **THEN** the database receives that literal SQL, including quotes, newlines and shell metacharacters, without executing it as a host command

#### Scenario: Invalid input
- **WHEN** both sources are supplied, neither source has SQL, extra positionals/options are supplied, or a zero-length stdin stream is passed
- **THEN** the command returns usage failure before touching the database

### Requirement: Existing isolated database only
`db:sql` SHALL use the selected sandbox's existing, reachable database without starting services, provisioning users/databases, installing or upgrading Magento, importing a dump, building a vendor cache, resetting a sandbox or contacting DDEV, production or another worktree's database.

#### Scenario: Missing or unavailable target
- **WHEN** the instance does not exist, the selected DB service is stopped/unhealthy, or the named database is absent or unreachable
- **THEN** the command reports a useful failure without creating, starting, preparing, resetting or substituting an instance or database

#### Scenario: Two independent worktrees
- **WHEN** two worktrees have differing data in their sandbox databases
- **THEN** SQL directed at either worktree can read or change only its own selected database

### Requirement: Shared exclusive instance lock
SQL execution SHALL hold the selected instance's existing exclusive lock across target verification, SQL execution and state accounting, and SHALL never run concurrently with that instance's tests, preparation, reset, down or cleanup.

#### Scenario: Busy target
- **WHEN** another operation holds the instance lock and `--no-wait` is selected
- **THEN** SQL is not sent and the command returns the existing busy status 73; without `--no-wait` it waits according to the existing lock policy

### Requirement: Data and operational output separation
SELECT results SHALL be written to stdout in a documented XML result-set representation that distinguishes NULL from text, escapes special characters and preserves UTF-8 values; multiple result sets SHALL remain in source order. Operational diagnostics and bounded summaries SHALL go only to stderr, without coloring or contaminating result rows.

#### Scenario: Rows with special values
- **WHEN** a query returns NULL, the string `NULL`, quotes, tabs, newlines or UTF-8 values
- **THEN** stdout preserves their distinct values and row/column association in the documented representation and stderr contains no SQL result row

#### Scenario: Multiple statements with later error
- **WHEN** a script produces a result set followed by a failing statement
- **THEN** previously emitted result data remains on stdout; stderr reports the failure and does not misrepresent the script as wholly rolled back

### Requirement: Honest effects and recovery state
The command SHALL report the SQL client's actual nonzero exit status and useful concise failure context. A SQL attempt capable of mutating a GraphQL database SHALL invalidate its READY promise before execution, even when a later statement fails or the command is interrupted; it SHALL NOT declare the sandbox clean without existing baseline verification or restore. Integration SQL effects SHALL remain subject to the existing reset/test lifecycle.

#### Scenario: GraphQL mutation or uncertain script
- **WHEN** GraphQL SQL is submitted, including DML, DDL or an unclassified or partially failing script
- **THEN** the functional sandbox is left non-READY until its normal verification or recovery path proves cleanliness

#### Scenario: DDL or partial DML failure
- **WHEN** a multi-statement script changes data/schema and later fails
- **THEN** the command returns failure, warns that earlier effects may persist, and does not promise global rollback or overwrite the baseline

#### Scenario: Confidential connection details
- **WHEN** the command succeeds or fails
- **THEN** it does not expose credentials, DSNs, auth files or environment dumps in output or diagnostic logs; the documented stdin form avoids placing the SQL text in a shell command argument
