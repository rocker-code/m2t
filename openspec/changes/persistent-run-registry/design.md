# Design

## Context

See proposal.md for motivation. Relevant current reality at `eb40523`:

- Host state lives in `$XDG_STATE_HOME/m2t` (`lib/worktree.sh::m2t_state_dir`): `locks/` (flock, kernel-released on death) and `instances/<instance>.last-run` (mtime only, deleted by `m2t_instance_remove` and `down`).
- `lib/cli.sh::m2t_main` owns the only EXIT trap (`rm -rf "$M2T_TMP"`). `cmd_test.sh`/`cmd_graphql.sh` install INT/TERM traps (`m2t-stop`, `exit 130`) only around the PHPUnit exec.
- Integration JUnit/timings exist in the runner tmpfs only when the CLI passes `--junit`/`--timings` to `m2t-run`; GraphQL always writes `/m2t/out/junit.xml` and `graphql-timings.tsv`.
- `common.sh::m2t_timing_start/record` append phase rows to `M2T_TIMING_FILE` only when set. Phase names already exist: `prerequisites, image, vendor, lock_wait, services, snapshot, runner_wall` (integration) and `prerequisites, lock_wait, image, vendor, services, snapshot, preparation, http_readiness, phpunit` (GraphQL).
- `runner/bin/m2t-run` and `m2t-graphql` write the session ID to `/m2t/out/run.sid`; `m2t-stop` kills that session.
- The worktree is mounted read-only and the snapshot is an rsync of `/src` (`m2t-sync`), so the code tested is whatever the worktree contains during the sync window.
- The host is documented as needing only Docker/Compose; `git` is already used on the host by `m2t graphql` (`git ls-files`). Tests run in the runner image (has `git`, `php`, `procps`) with a stubbed `docker`.

## Goals / Non-Goals

**Goals:** one durable record per execution; a stable `m2t.run` v1 document for consumers; verification that never trusts containers or stale files; minimal, additive hooks into the command paths that #11 and #14 also edit.

**Non-Goals:** grouped/manifest runs (#15), test selection or sufficiency decisions (workflow), log redaction, remote upload/transport of evidence (my-ai-skills #31 owns transport), changing `m2t status`, automatic retention, measuring a speed-up.

## Architecture

```
 m2t test|graphql
   |  validate args/tags/worktree           (no record on 64/65)
   v
 m2t_run_begin  ---- creates runs/<id>/ (0700), flock runs/<id>/lock (held by CLI tree)
   |                 record: preparing, code identity #1, selection, settings, tags
   |                 tee stdout/stderr -> output.log ; mirror timings -> timings.tsv
   v
 image / vendor / lock / services          (phase via timing mirror)
   v
  snapshot (m2t-sync) -> code identity #2  -> ambiguous if != #1
   v
 m2t_run_mark_running ; exec runner with -e M2T_RUN_ID (runner writes attribution tuple)
   v
  collect junit/timings into runs/<id>/ (always), copy to --junit/--timings if given
  code identity #3 after execution -> ambiguous if changed since snapshot
   v
 EXIT trap -> m2t_run_finalize(exit code): state, counts, artifacts+sha256, run.json, release lock

 m2t runs [show|export|verify|fingerprint]  -- reconcile non-terminal records:
     try flock -n runs/<id>/lock
       held, original PID alive -> preparing/running   (source host-process)
       held, original PID gone  -> detached            (source orphaned-client)
        free    -> matching runner ID + SID + start ticks + live session ? detached
                : incomplete (unknown; reconciled provisionally, recheck on query)
```

## Decisions

### D1. Storage location and layout
`$XDG_STATE_HOME/m2t/runs/<run-id>/` containing `run.json` (private structured metadata), `record` (private source used to regenerate `run.json`), lifetime `lock`, short-lived `update.lock`, `output.log`, `junit.xml`, `timings.tsv`. Created with `umask 077`. Rationale: reuses the existing state dir that outlives volumes and worktrees. Alternatives: a Docker volume (removed by down/gc — rejected); the worktree (must stay read-only — rejected); SQLite/jq (new host dependency — rejected).

### D2. Run ID
`run-<UTC yyyymmddThhmmssZ>-<8 hex from /dev/urandom>`, e.g. `run-20261104T032324Z-1a2b3c4d`. Sortable, distinct from instance names (`m2t-…`) and workflow IDs (`wf-…`). Creation uses `mkdir` (atomic; retry on collision).

### D3. Liveness proof by per-run flock plus original PID
The CLI opens `runs/<id>/lock` and holds an exclusive flock for its life, like `locks/<instance>.lock`; it also records its PID and `/proc/<pid>/stat` start ticks. Children inherit the fd (`docker compose exec` client, `tee`). Reconciliation:
- lock acquirable with `flock -n` → no surviving holder of the CLI lifetime lock (kernel release; immune to PID reuse) → runner check (D4) → `detached` (`runner-session`) or provisionally persisted `incomplete`;
- lock held and PID alive with the same start ticks → `preparing`/`running` (`host-process`);
- lock held but the original PID is gone or its start ticks differ → an orphaned child (e.g. the compose exec client after SIGKILL of the CLI) is still streaming but nobody will finalize → `detached` (`orphaned-client`).
The PID check can only downgrade a held lock to `detached`; it never proves activity alone. Rejected: PID + start time as the only proof (stale/reused PIDs, issue AC); lock only (would report an orphaned exec client as an active, finalizable run).

### D4. Detached runner attribution
`m2t-run` and both `m2t-graphql` phases write `${M2T_RUN_ID:-}` beside `run.sid`, with the session leader's `/proc/<pid>/stat` start ticks. Publish the ID/SID/start tuple atomically as **one** marker after `setsid` (not independently updated files); the marker is ephemeral and the next session replaces it. The CLI passes `-e M2T_RUN_ID` on each runner `exec`. Lock-free reconciliation reports `detached` only when the runner container of the recorded instance returns a matching run ID and a live session leader whose PID **and start ticks** match that marker; check the tuple again after the probe. A process with a reused SID, a stale marker, or a different run is not proof. Do not trust an orphaned lock holder as proof of PHPUnit: report `detached` with runner `unverified` until independently probed. Interrupted-run report capture (D5) also checks attribution before reading runner tmpfs. Docker calls are bounded (`timeout`); failures yield re-verifiable `incomplete` with `verification.runner: "unverified"`. Rejected: harvesting runner exit codes after host loss (needs a durable runner result marker and ownership rules; kept out of v1 — the result stays unknown).

### D5. States and finalization
Terminal mapping **only on observed CLI exit**: `0 → passed`, `130 → interrupted`, any other code → `failed` (with `phase`). Non-terminal: `preparing` (from begin until the runner PHPUnit exec), `running` (from `m2t_run_mark_running`), `detached` (query-time only). `incomplete` is an unknown result, recorded provisionally with `terminal: false`, `exit_code: null`, and rechecked on every subsequent query: a later verified runner can promote it to `detached`; a late normal finalizer can still commit its observed terminal result. Do not turn transient Docker unavailability into permanent evidence of runner death. `cli.sh::m2t_main` EXIT trap captures `$?` before cleanup, finalizes once, then removes `$M2T_TMP`, preserving the original code even when registry I/O fails. Interruption before the existing INT/TERM trap is installed still exits 130: `m2t_run_begin` installs `trap 'exit 130' INT TERM`, which the command's own traps replace and restore around the PHPUnit exec (they already end with `exit 130`). On interruption finalize makes one bounded, best-effort read of the runner's JUnit/timings only when the runner marker matches; mark captured reports `partial: true`. When capture fails, leave an explicit absent/unverified reason. Atomic record publication and a separate short-lived record-update lock serialize readers/finalizer/reconciliation; do not use the CLI lifetime lock as an exclusive write lock while the CLI holds it.

### D6. Always-on artifact capture
- Output: `m2t_run_begin` saves fds 1/2 and redirects them through `tee -a output.log` (process substitution); finalize restores the saved fds and waits for the tee processes before hashing. Use a tested EOF/wait mechanism with no inherited pipe writers preventing finalization; preserve stdout/stderr live and exit status of the test command (never a tee pipeline). If a writer survives CLI loss, hash only a stable completed copy; do not claim an in-flight log is intact. Coordination note for #11: after this change host stdout/stderr are pipes; any TTY detection must use the saved fd or not depend on host TTY.
- Timings: `m2t_timing_start/record` (common.sh) activate when `M2T_TIMING_FILE` **or** `M2T_RUN_TIMING_FILE` is set and append the same row to each that is set; the direct header/prerequisite/runner-row writes in `cmd_test.sh`/`cmd_graphql.sh` also go to the run file. Inside the runner `M2T_RUN_TIMING_FILE` is unset, so runner behavior is unchanged.
- JUnit/runner timings: integration always passes `--junit --timings` to `m2t-run` (existing flags; no runner logic change). The host streams `/m2t/out/junit.xml` and runner timings into the run dir, then copies to the user's `--junit`/`--timings` path with today's messages and warnings. GraphQL does the same with its existing outputs. Attribute a report to this run before reading it; GraphQL `prepare` removes previous reports but an early failure still records explicit absence. Preserve existing user-path behavior on write failure.
- Counts: parse actual PHPUnit JUnit root/child suites without counting parent and child totals twice (PHPUnit 10 GraphQL child suites need not have counts on the root); if JUnit is absent, truncated or unparsable, `counts: null`, not zero.

### D7. Code identity
Run with `GIT_OPTIONAL_LOCKS=0 git --no-optional-locks -C <worktree>` so the index is never refreshed or written. Anchor `head = rev-parse HEAD`, `branch = symbolic-ref --short -q HEAD`, inspect `status --porcelain=v1 -z --untracked-files=all` and the index stage/mode. Parse NUL-separated rename records and filenames without line splitting, hash working-tree bytes and symlink targets for changed/tracked/untracked paths with a path-safe per-file mechanism (not `hash-object --stdin-paths`, which is newline-delimited); encode names, modes, staged-only changes, deletions and type changes unambiguously. No Git object writes. Include staged changes in the dirty fingerprint even where the on-disk bytes match HEAD; a cached index stage change must not be misreported as clean. Fingerprint = `sha256:` over a canonical, NUL-framed, sorted representation of HEAD + status/index + changed-path contents. Include only paths inside the snapshot scope, excluding `m2t-sync`'s explicit filters (`.git`, vendor/generated/var, integration tmp, integration `src/app/code/Magento`, GraphQL environment exclusions). Check for ignored-but-copied files without storing their names or contents; if present, mark identity `unavailable` with a generic reason rather than falsely claiming an exact code identity or disclosing a sensitive ignored file. Capture before sync, after sync and after execution; if changed, unreadable, or the HEAD/index changes during any capture, mark `ambiguous` with a reason and retain available fingerprints. A post-sync/after-execution equality check cannot prove absence of transient A→B→A edits: never promise a byte-exact snapshot identity for an uncontrolled writer. Record this as a residual risk and require the consumer to treat `ambiguous`/`unavailable` or known external mutation as unpinnable evidence. Repository = `remote get-url origin` with any URL userinfo removed; reject/suppress remote strings that might contain credentials in query/fragment or nonstandard syntax. Capture duration is recorded as `code.capture_ms` (not a timings row). `m2t runs fingerprint [--json]` uses the same algorithm. Vendor remains identified by `vendor_key`.

### D8. Public contract `m2t.run` v1

```json
{
  "schema": "m2t.run", "schema_version": 1,
  "run_id": "run-20261104T032324Z-1a2b3c4d",
  "kind": "integration | graphql",
  "state": "preparing | running | detached | passed | failed | interrupted | incomplete",
  "terminal": true,
  "phase": "services | null",
  "exit_code": 1,
  "times": {"created_at": "2026-11-04T03:23:24.123Z", "running_at": "…|null", "finished_at": "…|null", "duration_ms": 1234},
  "verification": {"verified_at": "…", "source": "host-process | final-record | orphaned-client | runner-session | reconciled",
                   "runner": "alive | gone | unverified | null", "reason": "string|null"},
  "process": {"host": "hostname|null", "pid": 123, "pid_start_ticks": "…", "instance": "m2t-…", "sandbox_id": "string|null"},
  "code": {"repository": "https://github.com/o/r.git|null", "worktree": "/abs/path|null", "head": "sha|null", "branch": "string|null",
           "identity": "clean | dirty | ambiguous | unavailable", "fingerprint": "sha256:…|null",
           "fingerprint_after_snapshot": "sha256:…|null", "changed_paths": 0, "reason": "string|null", "capture_ms": 12},
  "selection": {"args": ["app/code/…", "--filter", "RanchoClub"], "config": "string|null", "adapter": "rancho|null"},
  "environment": {"runner_image": "ref", "runner_image_id": "sha256:…|null", "vendor_key": "string|null",
                  "settings": {"M2T_PHP_MEMORY_LIMIT": "6G"}},
  "tags": {"workflow_run": "wf-…", "issue": "12", "stage": "apply"},
  "counts": {"tests": 3, "assertions": 9, "failures": 1, "errors": 0, "skipped": 0},
  "artifacts": [{"name": "output.log", "kind": "log", "status": "present | absent | excluded", "bytes": 1, "sha256": "…",
                 "partial": false, "sensitive": true, "reason": "string|null"},
                {"name": "junit.xml", "kind": "junit"}, {"name": "timings.tsv", "kind": "timings"}],
  "exports": {"junit": {"path": "/host/path", "written": true}, "timings": {"path": "…", "written": true}}
}
```

List output: `{"schema": "m2t.run-list", "schema_version": 1, "verified_at": "…", "runs": [<m2t.run>…]}`. `terminal` is true only for `passed|failed|interrupted` observed by the CLI; for `preparing|running|detached|incomplete` it is false. `finished_at` and `duration_ms` are null until a witnessed final exit; `verification.verified_at` changes on query, but never replaces the immutable creation/finish times. All artifact entries have the same complete shape and stable type (`bytes`/`sha256` null when absent/excluded); `status` reflects the exported copy when exporting. Settings allowlist: `M2T_PHP_MEMORY_LIMIT, M2T_OPCACHE_CLI, M2T_STARTUP_TIMEOUT, M2T_DB_IMAGE, M2T_SEARCH_IMAGE, M2T_AMQP_IMAGE, M2T_DB_TMPFS_SIZE, M2T_SEARCH_HEAP, M2T_RUNNER_IMAGE, M2T_GRAPHQL_ADAPTER` (only those set and validated as non-sensitive). JSON is rendered by a tested bash escaper (`\`, `"`, control characters) — no host jq/python. Consumers MUST ignore unknown fields; a new state, removal, rename or type change bumps `schema_version`. Separation from workflow runs: `run_id` is M2T-owned; workflow identity is only in `tags`.

### D9. Commands and options
- `m2t test|graphql … --tag <key>=<value>` (repeatable): keys restricted to `workflow_run`, `issue`, `stage` (reject duplicates and secret-looking or unknown keys); value `^[A-Za-z0-9][A-Za-z0-9._:/#@+=-]{0,255}$`; validate with the other arguments (exit 64, no record). Values are caller-supplied identifiers, never automatically copied from environment secrets. GraphQL passes these like other M2T options (not to PHPUnit).
- `m2t runs [--json] [--limit N] [--tag k=v]…` (default limit 20, newest first); `m2t runs show <id> [--json]`; `m2t runs export <id> <dest-dir> [--include-reports] [--include-logs]` (dest must not exist or be empty; writes sanitized `run.json` with `export` metadata, artifacts, `SHA256SUMS`); `m2t runs verify <id|dir>` (exit 0 intact / 1 mismatch or missing; 64 unknown); `m2t runs fingerprint [--json]` (honors `--worktree`). Name follows the repo's single-word commands (`status`, `gc`); `runs` avoids confusion with `test` execution.
- `m2t runs` needs Docker only for reconciling a non-terminal record; terminal-only queries work without Docker.
- `m2t gc --runs-older-than <duration>` reuses `m2t_parse_duration`; removes terminal runs whose `finished_at` is older, taking each run lifetime lock with `flock -n` (skip if held), then its update lock and rechecking terminal/age before deletion. Plain `gc`, `down`, `reset` never touch `runs/`.

### D10. Sensitive data and log policy
`run.json` never stores env values outside the allowlist, `COMPOSER_AUTH`, `M2T_COMPOSER_AUTH_FILE`, unsafe remote strings or arbitrary raw PHPUnit options/values. Record recognized safe relative test-path selectors and a `--filter` value only when it matches a bounded test-identifier allowlist (`^[A-Za-z_][A-Za-z0-9_\\]{0,127}$`); otherwise use `[redacted]`, without a raw or digest copy of the unsafe value. Preserve option names, but redact other arbitrary option values and `--config` paths. This is honest evidence of selection, not a claim that redacted values prove exactly which tests were selected. Do not put raw diagnostic text containing env values in `verification.reason`; use fixed reason codes. Directories `0700`, files `0600`; exported directory/files also private regardless of umask, including a pre-existing empty destination. No symlink traversal in run directories or export destinations, no arbitrary `run-id` path traversal; use atomic temporary writes under the same private directory. `output.log` (including GraphQL service diagnostics) and JUnit testcase names/output can contain credentials or customer data; treat **both** as sensitive, do not export either by default. `timings.tsv` and sanitized `run.json` are the default portable bundle; an explicit `--include-reports` opts into JUnit and `--include-logs` opts into logs, each warning that contents are unredacted and need manual review. Verify checksums only for included artifacts, mark excluded ones explicitly, and do not include local absolute report paths or host/worktree paths in the exported metadata (preserve typed fields as `null` and document redaction). Never claim export is safe to publish automatically. Resolved from issue #12 ("revisão de conteúdo sensível") and my-ai-skills #31 ("não publicar por padrão").

## Expected touched files (for serialization with #11/#14/#13)

| File | Change | Overlap |
|---|---|---|
| `skills/m2t-integration-tests/scripts/lib/run_registry.sh` | new: begin/mark_running/finalize, identity, JSON, reconcile | none |
| `skills/m2t-integration-tests/scripts/lib/cmd_runs.sh` | new: `runs` subcommands | none |
| `skills/m2t-integration-tests/scripts/m2t`, `tests/cli/helpers.bash` | add libs to source list | low |
| `lib/cli.sh` | dispatch `runs`, usage text, EXIT trap calls finalize | low (#11 may edit usage) |
| `lib/common.sh` | timing helpers mirror to `M2T_RUN_TIMING_FILE` | **#11** (phase announcements likely reuse these helpers) |
| `lib/cmd_test.sh` | parse `--tag`; begin after validation; identity after `m2t-sync`; mark running; `-e M2T_RUN_ID`; always `--junit --timings`; collect into run dir | **#11, #14** |
| `lib/cmd_graphql.sh` | same hooks | **#11, #14** |
| `lib/cmd_gc.sh` | `--runs-older-than` | none |
| `runner/bin/m2t-run`, `runner/bin/m2t-graphql` | publish run/SID/start-ticks attribution marker | **#11** (PHPUnit invocation), #13 none |
| `tests/cli/runs.bats`, `tests/cli/run-registry.bats` (new) | coverage | none |
| `README.md`, `skills/m2t-integration-tests/SKILL.md` | docs | low |

Not touched: `instance.sh`, `vendor.sh`, `m2t-sync`, `m2t-vendor-build`, compose files, `cmd_status.sh`, `cmd_down.sh`, `cmd_reset.sh`. Hooks are single calls placed after argument validation, after `m2t-sync`, before/after the runner exec and in the report-collection block, so rebasing over #11/#14 is mechanical. Suggested order: whichever of #11/#14 merges first, this rebases; no hard dependency.

## Risks / Trade-offs

- [tee changes host stdout to a pipe; stdout/stderr interleaving in `output.log` may differ slightly from the terminal] → live passthrough unchanged; documented; #11 notified via the coordination note.
- [Finalize after SIGHUP/SIGTERM before traps] → begin installs INT/TERM trap; SIGKILL is covered by reconciliation (`incomplete`).
- [Large logs fill disk] → explicit `gc --runs-older-than`; documented; no automatic deletion (issue asks for explicit retention).
- [Fingerprint cannot prove a concurrent A→B→A modification or identify ignored-but-copied content] → mark ignored-but-copied snapshots `unavailable`, document the window and require a stable writer/immutable checkout for consumer proof; vendor via `vendor_key`.
- [Always-on JUnit for integration adds `--log-junit` overhead] → small XML write; measured once in the live smoke and reported.
- [Runner script edit changes the local image hash and vendor key once] → expected for any runner change; noted in PR.
- [Docker inspection during reconcile hangs] → bounded `timeout`, result `unverified`.
- [Concurrent queries reconciling the same record] → short-lived separate record-update lock for queries and finalizer; CLI lifetime lock is not acquired for writing; `run.json` replaced atomically (`mv`).

## Migration Plan

Additive. Existing `instances/*.last-run`, `m2t status`, `--junit`, `--timings` unchanged. Runs before this release have no records. Rollback = revert; `runs/` is inert for older versions and can be deleted manually.

## Test matrix (risk-based)

| Scenario | Acceptance criterion / risk | Layer | Test |
|---|---|---|---|
| Passing and failing stubbed runs (integration + graphql) without report options | AC1, T1: distinct records, state, exit code, artifacts | CLI Bats (stub docker/compose) | new `run-registry.bats` |
| Same with `--junit/--timings` | AC1, AC7: user paths unchanged, run copies | CLI Bats | new + existing `timings.bats` unchanged |
| Modify tracked/untracked file on same HEAD; staged-only change; rename/deletion/symlink and newline path; clean repeat; non-git dir; index mtime unchanged | AC2, T3, read-only worktree | CLI Bats with temp git repo | new |
| Tree changes between pre/post snapshot or after snapshot during PHPUnit; ignored-but-copied file | concurrent change / false identity risk | CLI Bats (stub `m2t-sync` or runner mutates file) | new |
| Exit 69 in services; exit 130 via trap; exit 1 with JUnit counts | AC5 | CLI Bats | new |
| Lock held + PID alive → running; lock held + PID gone → detached; lock free + runner ID/SID/start match → detached; free + no runner → provisional incomplete, then runner returns → detached; Docker unavailable → unverified | AC3, AC5, T4 (logic) | CLI Bats (background holder, stub docker exec) | new |
| PID reused / stale lock file | AC3 | CLI Bats (record with live unrelated PID, unlocked) | new |
| `down`/`reset`/`gc` keep `runs/`; `gc --runs-older-than` prunes only old terminal | AC4, retention | CLI Bats | new + existing `gc.bats` |
| Export default excludes logs **and JUnit**; opt-in reports/logs; verify moved dir; tampered/missing artifact, symlink destination rejected | AC6, T5 | CLI Bats | new `runs.bats` |
| Credentials/env/remote userinfo/unsafe selectors and paths absent; dir mode 0700; invalid or secret-looking tag exit 64 | AC6 | CLI Bats | new |
| `runs show --json` validates (`php -r json_decode`), schema fields/types | contract v1 | CLI Bats | new |
| Runner publishes atomic attribution tuple and stale SID/start rejected | D4 | runner Bats (`tests/runner`) | extend existing |
| Existing suites `tests/run.sh` (runner + cli) | AC7 regression | Bats | existing, must pass |
| Real run passes/fails, Ctrl-C, `down`, record + artifacts survive; SIGKILL host CLI then reconcile (T2/T4) | AC4/AC5 end-to-end | live isolated | new `tests/live/run-registry.sh <candidate-image> <Magento worktree>` (Docker; run once on final candidate, not in planning) |

Implementer commands: `tests/run.sh tests/cli/run-registry.bats tests/cli/runs.bats` (focused), `tests/run.sh` (full required suite), `shellcheck` on changed scripts if available, `tests/live/run-registry.sh <candidate-image> <Rancho-pinned worktree>` on the final candidate (needs Docker, a Magento worktree with a small passing and a small failing integration test or `--filter`, and Composer credentials only for a cold vendor cache).

## Open Questions

None blocking for the producer. Any consumer-specific mapping after M2T merges needs a final `contract-handoff`; do not silently add a state, change field meaning or expose an unsafe field within v1.

## Consumer handoff boundary (design review, not final freeze)

| Consumer scenario | Producer operation/fields | Authoritative fact and enforcement | Dependency |
|---|---|---|---|
| my-ai-skills #31: bind evidence to code/selection and verify a portable handoff | `runs show <id> --json`: `code`, `selection`, `environment`, `counts`, `artifacts`; `runs export`/`verify` | Snapshot captures before/after and after execution; local export integrity (not test sufficiency); sensitive artifacts require explicit opt-in | Final freeze against merged M2T #12; consumer chooses its own transport and checks its canonical #35 fingerprint, not byte-for-byte equality with M2T's distinct algorithm |
| my-ai-skills #32: verify state rather than container presence | `runs show <id> --json`: `state`, `terminal`, `verification`, `times`, `exit_code`; `--tag workflow_run=…` | Host lifetime lock + CLI start identity, runner marker with ID/SID/start identity, or witnessed CLI exit | Final freeze against merged M2T #12; `incomplete` and `detached` never imply success; state observation is not evidence-integrity approval |
| M2T #15: associate individual executions | `run_id`, `kind`, `tags`, stable v1 schema | Registry owns each execution, not a grouped workflow verdict | Grouping remains #15, after #12 lands |

No consumer code or workflow policy is changed here. Field-level mapping is provisional until implementation and final freeze; absence of a mandatory field or a changed meaning blocks only the dependent adapter.
