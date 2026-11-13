# Tasks

## 1. Proven disposable ownership

- [ ] 1.1 Add per-invocation token, namespace, exclusive lock and atomic minimal receipt before any disposable creation in `cmd_exec.sh`; verify with focused `tests/cli/exec.bats` cases for unique worktree invocations and safe receipt contents.
- [ ] 1.2 Label and immediately track source/fresh-vendor/empty volumes with exact inspect-before-create collision rejection and inspect-after-create verification; test name collision and ensure keyed vendor caches remain unchanged (`tests/cli/exec.bats`).

## 2. Conservative reconciliation

- [ ] 2.1 Add bounded reconciliation at the start of `exec` after Docker availability: validate exact namespace/receipt/name/labels and age, acquire per-token nonblocking lock, verify no running or stopped container uses each candidate and recheck before deletion; prove T2/T3/T4 and Docker-query-failure preservation in focused Bats and `tests/live/exec.sh` with disposable fixtures.
- [ ] 2.2 Log partial sweep, preservation and failed deletion accurately while allowing a safe new invocation; prove T5 and cache preservation in Bats/live fixtures; document automatic-versus-manual legacy diagnosis in README and agent skill.

## 3. Invocation finalization

- [ ] 3.1 Install INT/TERM/HUP handling through preparation and tool execution, make own-container stop and own-volume cleanup bounded/idempotent, retain failed resources for later recovery and preserve first nonzero/interrupt status; test T1 and normal tool failure plus cleanup failure in `tests/cli/exec.bats` and focused live test.
- [ ] 3.2 Update CLI help/status documentation for signal/recovery behavior and verify native output/status/no-sensitive-logging with existing exec tests.

## 4. Integration checks

- [ ] 4.1 Run `bats tests/cli/exec.bats tests/cli/gc.bats` and shell syntax/lint for touched scripts; verify no cache/other-worktree regressions (install `bats` if absent in isolated test environment, never weaken assertions).
- [ ] 4.2 Run `tests/live/exec.sh` against an isolated Docker daemon/fixture state and the repository's required final CI gates on the candidate; record scenario → test evidence and any unavailable Docker prerequisites without claiming a pass.

## Workflow follow-up

- Archive/sync this change on the issue branch after Apply tests, verification and strict validation pass, then review the archived delta and synchronized spec in the same PR.

## Proof matrix (planned; not execution evidence)

| Scenario | Risk / acceptance | Proving layer | Planned evidence |
| --- | --- | --- | --- |
| T1 normal/INT/TERM/HUP in preparation and tool | Own cleanup, status/native output | Bats + focused live Docker | `tests/cli/exec.bats`, `tests/live/exec.sh` |
| T2 abrupt kill, eligible later | Recover owned disposable only | Live Docker | `tests/live/exec.sh` with separate XDG state fixture |
| T3 overlapping worktrees, in-use and stopped container | Preserve active/referenced volumes | Bats + live Docker | Lock and container-reference fixtures |
| T4 legacy/mismatch/query failure | Fail closed, diagnostic | Bats + live Docker | Exact-label/receipt and Docker probe failures |
| T5 failed removal / tool failure | Original error survives and failure visible | Bats | Stubbed Docker removal failures |
| Existing cache and access modes | No shared-cache deletion or access regression | Bats + live Docker | `tests/cli/gc.bats`, `tests/live/exec.sh` |

Before live Docker runs: confirm fixture owner, daemon, mounted checkout, image/tool versions and isolation from concurrent invocations. Focused suite is feedback, not a substitute for final required gates. Policy read: global `implement-issue/references/TEST_STRATEGY.md` and `WORKTREES.md` at planning base `85865ace`; recheck them in Apply.
