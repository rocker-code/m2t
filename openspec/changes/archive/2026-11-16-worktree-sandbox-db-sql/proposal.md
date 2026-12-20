# Proposal

## Why

Issue [#47](https://github.com/rocker-code/m2t/issues/47) needs a direct SQL command for an *existing* Magento test sandbox without asking agents to discover Docker containers or handle database credentials. The merged [#46 / PR #48](https://github.com/rocker-code/m2t/pull/48) output policy distinguishes requested data from operational summaries; this command must preserve that distinction while protecting per-worktree and functional-sandbox isolation.

## What Changes

- Add `m2t [--worktree <path>] db:sql [--scope integration|graphql] [--sandbox-id <token>] [--no-wait] [--] [<SQL>]`, accepting either one literal SQL argument or non-interactive stdin (not both). The default scope is integration; GraphQL scope uses the existing empty/default token or an explicitly selected `--sandbox-id`.
- Execute against only the selected **already-running, available** sandbox database with its existing database-scoped `magento` account (never root), under its instance lock; do not start services, install, build vendor, reset or select from Docker listings.
- Keep SQL results on stdout and bounded operational errors/summary on stderr. Preserve the SQL client's nonzero status and flag possible partial effects, but never pass through client diagnostics that could echo the SQL or credentials; document result representation and recovery behavior.
- Cover routing, literal input, locking, absence/ambiguity, cross-database privilege denial, data fidelity, DML/DDL, failure hygiene and secret-safe diagnostics with focused tests and CLI/help examples on explicitly owned disposable fixtures.

## Capabilities

### New Capabilities

- `sandbox-sql-execution`: SQL input, target selection, execution, result and failure contracts for an existing worktree test database.

### Modified Capabilities

- None. The existing `execution-output-policy` already reserves stdout for explicitly requested SQL data and stderr for operational results; GraphQL's READY/DIRTY and baseline contract remains unchanged.

## Impact

Host CLI dispatch/help and new command library in `skills/m2t-integration-tests/scripts/`, optional narrowly scoped runner-side DB access where needed, `tests/cli/`, a disposable MariaDB isolation fixture and a separate, valid disposable consumer GraphQL fixture, README/skill examples. Reuse existing worktree identity, Compose labels, locks, integration and GraphQL project names, DB names and #46 result conventions. No changes to Magento application/schema, sandbox topology, database provisioning or startup, vendor cache, GraphQL test baseline/restore logic, external environments or public run registry. Never use an existing user sandbox for destructive SQL or recovery tests.
