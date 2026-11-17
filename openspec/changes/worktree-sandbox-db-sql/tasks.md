# Tasks

## 1. Selection, input and confinement

- [ ] 1.1 Add `db:sql` routing, help and a command library using existing worktree/GraphQL identity and lock helpers; verify focused Bats cases for default/explicit worktree, GraphQL default/token, invalid selectors, ambiguous/mismatched labels and `--no-wait` status 73.
- [ ] 1.2 Validate one literal SQL argument versus non-interactive stdin and reject empty/conflicting input before DB contact; verify Bats fixtures for quotes, multiline, metacharacters, `--` and failure codes without shell evaluation.
- [ ] 1.3 Probe exactly one matching running/healthy DB container and named existing database under lock, without Compose startup or vendor preparation; verify stubbed absence, stopped/unhealthy service, duplicate/mismatched labels and database failure cases make no `up`, reset or fallback calls.

## 2. SQL execution and result data

- [ ] 2.1 Stream literal SQL through the selected DB's internal MariaDB client, preserving its real status and stdout XML result stream separately from bounded stderr; verify a real MariaDB-focused test for SELECT argument/stdin, NULL versus string `NULL`, UTF-8, quotes/newlines, multiple result sets, DML/DDL and a later-statement error retaining prior rows and effects.
- [ ] 2.2 Add CLI/README/skill examples of default integration, explicit GraphQL `--sandbox-id`, stdin for sensitive SQL, XML representation, partial effects and recovery; verify help and documentation examples against the implemented options with Bats/help checks.

## 3. GraphQL baseline boundary

- [ ] 3.1 Under the functional instance lock require an existing READY installation/valid baseline and atomically mark DIRTY before sending SQL, refusing execution if state cannot be verified/changed; verify focused tests for SELECT, DML, DDL, client failure and interruption leaving non-READY, with no baseline overwrite or implicit GraphQL preparation.
- [ ] 3.2 Exercise real selected integration and functional MariaDB sandboxes across two isolated fake Magento worktrees; prove distinct DB identities, isolation, no service startup and GraphQL normal prepare recovery after a dirty/partial SQL run using the existing live GraphQL fixture pattern when prerequisites are present.

## 4. Integration verification

- [ ] 4.1 Run `tests/run.sh tests/cli/<new-db-sql>.bats` and affected `graphql-identity.bats`, `lock.bats`, `help.bats` first; then the required `tests/run.sh` CLI/runner checks and applicable live MariaDB proof on an isolated sandbox, recording actual commands/results and preflight (vendor/toolchain, mounted checkout, fixture ownership/cleanup, Docker isolation). Do not substitute local runs for exact-SHA hosted gates.
- [ ] 4.2 Run ShellCheck and strict OpenSpec validation, check no credentials/raw SQL in diagnostics, self-review requirement-to-test evidence, and record remaining environment/hosted gates honestly before archive.

## Evidence matrix (plan, not test results)

| ID / requirement | Concrete risk or acceptance | Proving layer and planned evidence |
| --- | --- | --- |
| T1 / selection | Default integration and explicit worktree, GraphQL token, two worktrees never cross | `tests/cli/graphql-identity.bats` patterns + new `tests/cli/db-sql.bats`; `tests/live/graphql-state.sh` fixture pattern for real isolation |
| T2 / input | Literal arg and stdin with quotes/newlines/metacharacters, conflict/empty rejection | New Bats CLI input stubs plus MariaDB fixture with two SQL sources |
| T3 / existing DB | Absent, duplicate/mismatched, stopped/unhealthy or DB absent cannot start/create/reset | New Bats Docker stub asserting exact calls and errors; existing `tests/cli/instance.bats` patterns |
| T4 / locking | `--no-wait` 73 and no SQL concurrently with tests/reset | Existing `tests/cli/lock.bats` and `graphql-identity.bats` plus new command Bats lock case |
| T5 / results | NULL/text distinction, UTF-8, escaping, ordered multi-results and stdout/stderr separation | Focused real MariaDB test + byte-level stdout/stderr checks; #46 `execution-output-policy` |
| T6 / effects | DML/DDL partial effects, real nonzero status, no false GraphQL READY on error/interruption | Real MariaDB partial script + GraphQL state test using `tests/live/graphql-state.sh` fixture pattern |
| T7 / secrets | No password/DSN/auth file or unrequested SQL in diagnostics; documented stdin | CLI Bats stderr/log checks and `tests/live/no-credentials.sh` as applicable |

Preflight before real suites: `tests/run.sh` uses its own test image, `tests/cli/helpers.bash` supplies fake worktrees and Docker stubs; real MariaDB proof needs Docker and disposable, explicitly selected per-worktree instances (GraphQL requires the Rancho committed fixtures/image). Confirm worktree mount, image/client version, fixture existence, owned rollback/cleanup, locks and whether DB already exists before the expensive live run. No broad shared configuration changes; real consumers checked: integration `cmd_test.sh`/`cmd_reset.sh`, GraphQL `cmd_graphql.sh`/`runner/bin/m2t-graphql`, `cmd_down.sh`/`cmd_gc.sh`, output `output_capture.sh`. Policy reviewed at base `04f027277e127890beb4058817b6d0634ce67645`: global `implement-issue/references/{TEST_STRATEGY,WORKTREES}.md` and `openspec-workflow/references/TEST_STRATEGY.md` (resolve against installed package on Apply). Tests are planned, NOT RUN in planning.

## Workflow follow-up

- In a fresh Apply session, compare current policy, verify this exact proposal SHA, implement and test; strictly validate, archive and sync on this feature branch before PR.
