# Tasks

## 1. Selection, input and confinement

- [x] 1.1 Add `db:sql` routing, help and a command library using existing worktree/GraphQL identity and lock helpers; verify focused Bats cases for default/explicit worktree, GraphQL default/token, invalid selectors, ambiguous/mismatched labels and `--no-wait` status 73.
- [x] 1.2 Validate one literal SQL argument versus non-interactive stdin and reject empty/conflicting input before DB contact; verify Bats fixtures for quotes, multiline, metacharacters, `--` and failure codes without shell evaluation.
- [x] 1.3 Probe exactly one matching running/healthy DB container and named existing database under lock as the sandbox `magento` user, never root, without Compose startup or vendor preparation; fail closed on any effective grants beyond the selected schema. Verify stubbed absence, stopped/unhealthy service, duplicate/mismatched labels, extra global/schema/role grants and database failure cases make no `up`, reset, root fallback or SQL execution calls.

## 2. SQL execution and result data

- [x] 2.1 Stream literal SQL through the selected DB's internal MariaDB client as `magento`, preserving its real status and stdout XML result stream while discarding untrusted raw client/Docker diagnostics. Verify a real MariaDB-focused test for SELECT argument/stdin, NULL versus string `NULL`, UTF-8, quotes/newlines, multiple result sets, DML/DDL and later-statement error retaining prior rows/effects; inject a unique sentinel-secret malformed statement and assert no SQL/sentinel/credential appears in stderr or any retained log while exit status remains real.
- [x] 2.2 On **owned disposable MariaDB-only fixtures**, create a second database with fixture setup privileges (never CLI root access), attempt qualified DML/DDL and `USE` followed by DML/DDL through `db:sql`; verify the second database is unchanged and CLI fails, while the target database is usable. Prove extra-grant drift fails closed, and record fixture ownership and cleanup checks.
- [x] 2.3 Add CLI/README/skill examples of default integration, explicit GraphQL `--sandbox-id`, stdin for sensitive SQL, XML representation, restricted database account, safe generic diagnostics, partial effects and recovery; verify help and documentation examples against the implemented options with Bats/help checks.

## 3. GraphQL baseline boundary

- [x] 3.1 Under the functional instance lock require an existing READY installation/valid baseline and atomically mark DIRTY before sending SQL, refusing execution if state cannot be verified/changed; verify focused tests for SELECT, DML, DDL, client failure and interruption leaving non-READY, with no baseline overwrite or implicit GraphQL preparation.
- [x] 3.2 Exercise real integration routing on the separately owned disposable MariaDB fixtures; never treat fake CLI worktrees as a valid GraphQL install. For functional recovery, use a pinned **disposable consumer checkout** with committed `docker/db/dump.sql`, `src/app/etc/env.php.template`, `src/dev/tests/api-functional/phpunit-rancho-graphql.xml.dist` and `src/dev/tests/api-functional/config/install-config-mysql.php.dist`, plus compatible image/vendor and a uniquely owned GraphQL token/state namespace. Verify the fixture and actual mounted checkout before setup, then test DIRTY/partial SQL and normal `m2t graphql` recovery only there; record owned resources, identity-checked cleanup or a concrete BLOCKED prerequisite, never fall back to an existing user sandbox.

## 4. Integration verification

- [x] 4.1 Run `tests/run.sh tests/cli/db-sql.bats` and affected `graphql-identity.bats`, `lock.bats`, `help.bats` first; then required `tests/run.sh` CLI/runner checks, MariaDB-only fixture proof and valid consumer functional proof when prerequisites are met. Record actual commands/results, fixture provenance/committed inputs, vendor/toolchain, mounted checkout, isolated state/token, ownership and cleanup. Do not substitute marker-only tests, fake GraphQL worktrees, existing user sandboxes or local runs for exact-SHA hosted gates.
- [x] 4.2 Run ShellCheck and strict OpenSpec validation, inspect sentinel-secret stderr/log bytes and least-privilege grants, self-review requirement-to-test evidence, and record blocked live fixtures or remaining environment/hosted gates honestly before archive.

## Evidence matrix (plan, not test results)

| ID / requirement | Concrete risk or acceptance | Proving layer and planned evidence |
| --- | --- | --- |
| T1 / selection | Default integration and explicit worktree, GraphQL token, two worktrees never cross | `tests/cli/graphql-identity.bats` patterns + new `tests/cli/db-sql.bats`; owned disposable MariaDB-only fixtures; **separately** valid pinned disposable consumer fixture for functional DB |
| T2 / input | Literal arg and stdin with quotes/newlines/metacharacters, conflict/empty rejection | New Bats CLI input stubs plus MariaDB fixture with two SQL sources |
| T3 / existing DB | Absent, duplicate/mismatched, stopped/unhealthy or DB absent cannot start/create/reset | New Bats Docker stub asserting exact calls and errors; existing `tests/cli/instance.bats` patterns |
| T4 / locking | `--no-wait` 73 and no SQL concurrently with tests/reset | Existing `tests/cli/lock.bats` and `graphql-identity.bats` plus new command Bats lock case |
| T5 / results | NULL/text distinction, UTF-8, escaping, ordered multi-results and stdout/stderr separation | Focused disposable MariaDB test + byte-level stdout/stderr checks; #46 `execution-output-policy` data-channel exception |
| T6 / effects | DML/DDL partial effects, real nonzero status, no false GraphQL READY on error/interruption | Owned disposable MariaDB partial script + **valid test project** setup and actual GraphQL recovery; `tests/live/graphql-state.sh` only verifies simulated baseline marker |
| T7 / secrets | Malformed secret SQL echoed by MariaDB must not leak to stderr/log while real exit code and earlier rows survive | Unique sentinel-secret failing SQL, byte-level stderr/retained evidence assertions plus existing no-credentials checks; stdin documented |
| T8 / privileges | `magento` only, no root fallback; qualified and `USE`-selected DML/DDL cannot change another DB; reject broader grants | Second fixture database in owned disposable MariaDB, identity/grants inspection, both cross-schema attempts with unchanged DB proof; stub unexpected-grants cases |

Preflight before real suites: `tests/run.sh` uses its own test image, `tests/cli/helpers.bash` supplies fake worktrees and Docker stubs. MariaDB-only proof uses two disposable, uniquely named instances and a second disposable database with setup-only privileged access (the public CLI remains `magento`-only). Functional proof requires a separately pinned, valid **disposable consumer checkout** with all four committed inputs listed in task 3.2, compatible image/vendor and isolated token/state; `tests/live/graphql-state.sh` is only a simulated-state test. Check fixture creation/ownership, explicit cleanup identities, source mount, image/client version, locks, database presence and no valuable existing instance before destructive statements or recovery. If the test project is unavailable, report that live obligation BLOCKED; never substitute another user's sandbox. No broad shared configuration changes; real consumers checked: integration `cmd_test.sh`/`cmd_reset.sh`, GraphQL `cmd_graphql.sh`/`runner/bin/m2t-graphql`, `cmd_down.sh`/`cmd_gc.sh`, output `output_capture.sh`. Policy reviewed at base `04f027277e127890beb4058817b6d0634ce67645`: global `implement-issue/references/{TEST_STRATEGY,WORKTREES}.md` and `openspec-workflow/references/TEST_STRATEGY.md` (resolve against installed package on Apply). Tests are planned, NOT RUN in planning.

## Workflow follow-up

- In a fresh Apply session, compare current policy, verify this exact proposal SHA, implement and test; strictly validate, archive and sync on this feature branch before PR.
