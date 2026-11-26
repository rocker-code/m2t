# Spec Delta

## MODIFIED Requirements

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

## ADDED Requirements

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
