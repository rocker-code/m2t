# Tasks

## 1. Registry core (host library)

- [ ] 1.1 Add `lib/run_registry.sh` (sourced by `scripts/m2t` and `tests/cli/helpers.bash`) with run ID generation (`run-<UTC>-<8hex>`, atomic `mkdir`, `umask 077`), private record storage, separate short-lived update lock, atomic `run.json` rendering with a bash JSON escaper and the v1 fields of design D8; verify with new `tests/cli/run-registry.bats` cases asserting `php -r json_decode` validity, field types and nullability, dir mode `0700`, file mode `0600`, and concurrent finalizer/query publication.
- [ ] 1.2 Implement `m2t_run_begin` (exclusive lifetime flock on `runs/<id>/lock`, host PID + start ticks, safe selection, settings allowlist, tags, `preparing`, stderr line `m2t: run <id>`, tee of fds 1/2 into `output.log`, `M2T_RUN_TIMING_FILE`, `trap 'exit 130' INT TERM`), `m2t_run_mark_running` and `m2t_run_finalize` (capture original `$?`, restore fds, close inherited tee writers/wait without hanging, state mapping 0/130/other, phase, PHPUnit 10 child-suite-safe counts, artifact status/bytes/sha256/partial/reason, release lock, never change exit code); verify with Bats for exit 0, 1 (child suites), 69 in `services`, 130, tee-process loss and late finalization after a provisional reconciliation.
- [ ] 1.3 Make `common.sh` timing helpers mirror rows to `M2T_RUN_TIMING_FILE` when set (active if either file is set); verify existing `tests/cli/timings.bats` passes unchanged and a new case shows the run copy without `--timings`.
- [ ] 1.4 Implement code identity (design D7: `--no-optional-locks`, porcelain v1 `-z`, NUL-safe path/mode/stage-aware byte hashing without Git object writes, snapshot exclusions, ignored-but-copied detection, sanitized origin URL, `clean|dirty|ambiguous|unavailable`, `capture_ms`); verify with Bats on a temp git repo: same HEAD + tracked/staged edit, rename, deletion, untracked or unusual newline path → distinct fingerprint; clean repeat → equal; ignored-but-copied or non-git → `unavailable`; `.git/index` mtime/content unchanged; unsafe origin URL not stored.

## 2. Command hooks

- [ ] 2.1 Wire `lib/cli.sh`: dispatch `runs`, usage text for `runs`, `--tag` and `gc --runs-older-than`, EXIT trap `m2t_run_finalize; rm -rf "$M2T_TMP"`; verify `tests/cli/help.bats` (updated for new usage lines) and that commands without a run leave no `runs/` entries.
- [ ] 2.2 Hook `lib/cmd_test.sh`: parse/validate `--tag` (exit 64 before record), call begin after argument/worktree validation and before `m2t_require_docker`, capture identity after `m2t-sync` and after execution (ambiguous on change), mark running before the `m2t-run` exec with `-e M2T_RUN_ID`, always pass `--junit --timings` to `m2t-run`, attribute JUnit/timings to this run before capture and copy to user `--junit`/`--timings` with existing messages; verify with stubbed-compose Bats for both report modes, invalid tag, snapshot and post-snapshot edits.
- [ ] 2.3 Hook `lib/cmd_graphql.sh` the same way (begin after input validation, identity after sync and execution, mark running before `m2t-graphql test`, `-e M2T_RUN_ID` on `prepare`/`test`, collect attributed JUnit/timings into the run dir); verify `tests/cli/graphql-command.bats` still passes and new cases cover passing/failing and preparation-failure GraphQL records without report options.
- [ ] 2.4 Make `runner/bin/m2t-run` and `runner/bin/m2t-graphql` publish the run ID, session leader PID and start ticks as one atomic marker after `setsid`, for both GraphQL phases; verify with a `tests/runner` Bats case for stale marker, new phase and reused PID.

## 3. Query, reconciliation, export, retention

- [ ] 3.1 Add `lib/cmd_runs.sh`: `m2t runs [--json] [--limit N] [--tag k=v]`, `runs show <id> [--json]` (unknown → 64), human table columns per spec, `m2t.run-list` JSON; verify with Bats on fixture records (ordering, limit, tag filter, JSON validity).
- [ ] 3.2 Implement reconciliation (design D3/D4): `flock -n` on lifetime lock; held + original PID/start ticks alive → host-process; held + PID gone → `detached` (`orphaned-client`, runner unverified); free → bounded Docker check of runner ID/SID/start identity → `detached`, else provisionally persist `incomplete`, rechecking on later queries; Docker unavailable → runner unverified; short-lived update lock serializes state writes. Verify with Bats for lock holder, mismatched/reused PID and SID, late runner observation after Docker recovery, finalizer/reconciler race, and stale unlocked lock file.
- [ ] 3.3 Implement `runs export <id> <dest> [--include-reports] [--include-logs]` and `runs verify <id|dir>` (relative artifact names, `SHA256SUMS`, logs and JUnit excluded by default, warnings for either opt-in, sanitized local-only paths and safe private destination); verify with Bats: export, move to another directory, verify 0; tamper/delete an included artifact → 1 naming it; excluded artifacts not silently treated as proof; non-empty/symlink destination → 64.
- [ ] 3.4 Implement `runs fingerprint [--json]` honoring `--worktree`; verify it equals the fingerprint recorded by a run on the same tree.
- [ ] 3.5 Add `m2t gc --runs-older-than <duration>` (reuse `m2t_parse_duration`, skip held run locks, report count) and confirm `down`, `reset` and plain `gc` leave `runs/` intact; verify with new cases in `tests/cli/gc.bats` and `run-registry.bats`.

## 4. Documentation and verification

- [ ] 4.1 Document in README.md and SKILL.md: run directory, `m2t runs` commands, states and verification sources (`incomplete` is re-verifiable unknown), `m2t.run` v1 summary and compatibility rule, `--tag`, log/JUnit sensitivity and export review policy, retention via `gc --runs-older-than`, fingerprint scope and transient writer limitation; verify help and docs match implemented options.
- [ ] 4.2 Run the full required suite `tests/run.sh` (runner + cli) and record pass counts; existing suites must pass with only the documented additions.
- [ ] 4.3 Add `tests/live/run-registry.sh <candidate-image> <Magento worktree>` and run it once on the final candidate: passing and failing run records, Ctrl-C → `interrupted`, `m2t down` keeps records/artifacts, SIGKILL of the host CLI during PHPUnit → `detached` then `incomplete`; record commands, outcomes and the measured `capture_ms` and always-on JUnit overhead in the PR.

## Workflow follow-up

- Archive the change after verification and include synced `openspec/specs/test-run-registry/spec.md` in the PR.
- After merge, run `contract-handoff` final-freeze against the merged SHA for my-ai-skills #31/#32 and M2T #15.
