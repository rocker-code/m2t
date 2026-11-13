# Tasks

## 1. Proven disposable ownership

- [x] 1.1 Add per-invocation token, namespace, exclusive lock and atomic minimal receipt before any disposable creation in `cmd_exec.sh`; verify with focused `tests/cli/exec.bats` cases for unique worktree invocations and safe receipt contents.
- [x] 1.2 Create source/fresh-vendor/empty volumes with daemon-assigned names and invocation/role labels; separate returned-name candidates from verified-owned receipt entries and cleanup set, rechecking identity before every normal/EXIT removal. Stub an existing/mismatched create return and changed label after verification; prove neither is deleted, and keyed vendor caches remain unchanged (`tests/cli/exec.bats`).
- [x] 1.3 Launch the tool with invocation labels and private exclusive cidfile, promote only a full inspected matching container ID to verified-owned, and recheck/remove by ID only. Test occupied intended name, missing/malformed cidfile, partial launch and name reuse in `tests/cli/exec.bats`; verify an unrelated container is never force-removed.

## 2. Conservative reconciliation

- [x] 2.1 Add bounded reconciliation at the start of `exec` after Docker availability: validate exact namespace/receipt/name/labels and age, acquire per-token nonblocking lock, verify no running or stopped container uses each candidate and recheck before deletion; prove T2/T3/T4 and Docker-query-failure preservation in focused Bats and `tests/live/exec.sh` with disposable fixtures.
- [x] 2.2 Log partial sweep, preservation and failed deletion accurately while allowing a safe new invocation; prove T5 and cache preservation in Bats/live fixtures; document automatic-versus-manual legacy diagnosis in README and agent skill.

## 3. Invocation finalization

- [x] 3.1 Install INT/TERM/HUP handling through preparation and tool execution, make verified-ID container stop and verified-owned volume cleanup bounded/idempotent after reinspection, retain unverified/failed resources for later diagnosis or eligible recovery, and preserve first nonzero/interrupt status; test T1, normal tool failure plus cleanup failure, and occupied container name in `tests/cli/exec.bats` and focused live test.
- [x] 3.2 Update CLI help/status documentation for signal/recovery behavior and verify native output/status/no-sensitive-logging with existing exec tests.

## 4. Integration checks

- [x] 4.1 Run `bats tests/cli/exec.bats tests/cli/gc.bats` and shell syntax/lint for touched scripts; verify no cache/other-worktree regressions (install `bats` if absent in isolated test environment, never weaken assertions).
- [x] 4.2 Run `tests/live/exec.sh` against an isolated Docker daemon/fixture state and the repository's required final CI gates on the candidate; record scenario → test evidence and any unavailable Docker prerequisites without claiming a pass.

## Workflow follow-up

- Archive/sync this change on the issue branch after Apply tests, verification and strict validation pass, then review the archived delta and synchronized spec in the same PR.

## Proof matrix (planned; not execution evidence)

| Scenario | Risk / acceptance | Proving layer | Planned evidence |
| --- | --- | --- | --- |
| T1 normal/INT/TERM/HUP in preparation and tool | Own cleanup, status/native output | Bats + focused live Docker | `tests/cli/exec.bats`, `tests/live/exec.sh` |
| T2 abrupt kill, eligible later | Recover owned disposable only | Live Docker | `tests/live/exec.sh` with separate XDG state fixture |
| T3 overlapping worktrees, in-use and stopped container | Preserve active/referenced volumes | Bats + live Docker | Lock and container-reference fixtures |
| T4 legacy/mismatch/query failure | Fail closed, diagnostic | Bats + live Docker | Exact-label/receipt and Docker probe failures |
| T4a volume pre-check/create race, unverified candidate, changed ownership before EXIT | No adoption/removal without verified creation and reinspection | Bats + live Docker | Existing-name stub, receipt/label mismatch and normal/EXIT cleanup |
| T4b container name collision, missing cidfile, name reuse | Never force-remove by reserved name; only verified full ID | Bats + live Docker | Competing container and partial launch fixtures |
| T5 failed removal / tool failure | Original error survives and failure visible | Bats | Stubbed Docker removal failures |
| Existing cache and access modes | No shared-cache deletion or access regression | Bats + live Docker | `tests/cli/gc.bats`, `tests/live/exec.sh` |

Before live Docker runs: confirm fixture owner, daemon, mounted checkout, image/tool versions and isolation from concurrent invocations. Focused suite is feedback, not a substitute for final required gates. Policy read: global `implement-issue/references/TEST_STRATEGY.md` and `WORKTREES.md` at planning base `85865ace`; recheck them in Apply.
