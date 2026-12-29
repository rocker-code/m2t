# Design

## Context

See proposal.md for motivation. Reconciled against merged producer baseline `1130e676ba2e674370786e15e8717fd5a0995cf6` on 2026-11-07; #11/#14 are no longer pending dependencies:

- Host state lives in `$XDG_STATE_HOME/m2t` (`lib/worktree.sh::m2t_state_dir`): `locks/` (flock, kernel-released on death) and `instances/<instance>.last-run` (mtime only, deleted by `m2t_instance_remove` and `down`).
- `lib/cli.sh::m2t_main` owns the host EXIT trap (`m2t_stage_fail "$?"; rm -rf "$M2T_TMP"`). Runner EXIT traps also close owned stages and remove `run.sid`. Preserve both stage finalizers. `cmd_test.sh`/`cmd_graphql.sh` install INT/TERM traps (`m2t-stop`, `exit 130`) only around the runner test exec.
- Integration JUnit/timings exist in the runner tmpfs only when the CLI passes `--junit`/`--timings` to `m2t-run`; GraphQL always writes `/m2t/out/junit.xml` and `graphql-timings.tsv`.
- `common.sh::m2t_timing_start/record` append phase rows to `M2T_TIMING_FILE` only when set. Phase names already exist: `prerequisites, image, vendor, lock_wait, services, snapshot, runner_wall` (integration) and `prerequisites, lock_wait, image, vendor, services, snapshot, preparation, http_readiness, phpunit` (GraphQL).
- `runner/bin/m2t-run` and `m2t-graphql` write the session ID to `/m2t/out/run.sid`; `m2t-stop` kills that session.
- The worktree is mounted read-only and the snapshot is an rsync of `/src` (`m2t-sync`), so the code tested is whatever the worktree contains during the sync window.
- The host is documented as needing only Docker/Compose; `git` is already used on the host by `m2t graphql` (`git ls-files`). Tests run in the runner image (has `git`, `php`, `procps`) with a stubbed `docker`.
- #11 delivered selection/stage lines and a fail-open PHPUnit tracer on stderr without TTY. `common.sh::m2t_stage_*` is independent of opt-in timings and owns its stage stack by `BASHPID`. GraphQL's bounded fresh-token `test-failure-stage` identifies PHPUnit versus data hygiene only for diagnostics; it does not establish result, liveness or report provenance.
- #14 delivered `m2t_services_ready`: one scoped AMQP cookie recovery at most, under the instance lock, with redacted diagnostics and exit 69 on readiness failure. Integration returns before runner/report I/O on readiness or snapshot failure; its current phase/JUnit/timings reset is after successful sync and before `m2t-run`. GraphQL locks before vendor work, stops HTTP before readiness, rechecks it before sync, and refuses sync when `m2t-stop` fails.
- GraphQL's runner rejects empty/skipped-only discovery with 64 after PHPUnit, then performs hygiene. A passing JUnit followed by restore failure exits 69 and leaves DIRTY; an earlier PHPUnit exit 1 followed by hygiene 69 still exits 1. A run verdict is never inferred from JUnit counts or a successful per-test event.
- #13's `runner/bin/m2t-snapshot-lib.sh` is the exact snapshot runtime catalog shared with vendor preparation; templates remain inputs. Fingerprinting must use that delivered boundary, not an earlier approximate list.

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
    |                 resolve declared report destinations; guard prior runner reports
   |                 tee stdout/stderr -> output.log ; mirror timings -> timings.tsv
   v
 image / vendor / lock / services          (phase via timing mirror)
   v
  snapshot (m2t-sync) -> code identity #2  -> ambiguous if != #1
   v
  m2t_run_mark_running ; exec runner with -e M2T_RUN_ID (runner writes attribution tuple)
     |                 running means runner invocation, NOT proof PHPUnit is active
   v
   collect only reports freshly attributed to this invocation; copy to user paths if given
  code identity #3 after execution -> ambiguous if changed since snapshot
   v
  EXIT trap -> capture status; close owned stages; m2t_run_finalize(status); cleanup; original exit

 m2t runs [show|export|verify|fingerprint]  -- reconcile non-terminal records:
     try flock -n runs/<id>/lock
       held, original PID alive -> preparing/running   (source host-process)
        held, original PID gone  -> probe runner; detached ONLY if runner proven alive
                                     else incomplete (source orphaned-client, runner unverified/gone)
         free    -> matching runner ID + SID + start ticks + live session ? detached
                 : incomplete (unknown; reconciled provisionally, recheck on query)
```

## Decisions

### D1. Storage location and layout
`$XDG_STATE_HOME/m2t/runs/<run-id>/` containing `run.json` (private structured metadata), `SHA256SUMS`, `record` (private source used to regenerate `run.json`), lifetime `lock`, short-lived `update.lock`, `output.log`, `junit.xml`, `timings.tsv`. Created with `umask 077`. Rationale: reuses the existing state dir that outlives volumes and worktrees. Alternatives: a Docker volume (removed by down/gc — rejected); the worktree (must stay read-only — rejected); SQLite/jq (new host dependency — rejected).

### D2. Run ID
`run-<UTC yyyymmddThhmmssZ>-<8 hex from /dev/urandom>`, e.g. `run-20261104T032324Z-1a2b3c4d`. Sortable, distinct from instance names (`m2t-…`) and workflow IDs (`wf-…`). Creation uses `mkdir` (atomic; retry on collision).

### D3. Liveness proof by per-run flock plus original PID
The CLI opens `runs/<id>/lock` and holds an exclusive flock for its life, like `locks/<instance>.lock`; it also records its PID and `/proc/<pid>/stat` start ticks. Children inherit the fd (`docker compose exec` client, `tee`). Reconciliation:
- lock acquirable with `flock -n` → no surviving holder of the CLI lifetime lock (kernel release; immune to PID reuse) → runner check (D4) → `detached` (`runner-session`) or provisionally persisted `incomplete`;
- lock held and PID alive with the same start ticks → `preparing`/`running` (`host-process`);
- lock held but the original PID is gone or its start ticks differ → an orphaned child (possibly just `tee`) still holds the fd, **not** proof of an active runner. Probe the runner as in D4: only a correctly attributed live session yields `detached` (`runner-session`); otherwise yield provisional `incomplete` (`orphaned-client`, runner `gone` or `unverified`) with no exit code. Never infer a PHPUnit process from a Compose client either.
The PID check can only downgrade `preparing`/`running`; it never proves activity alone. Rejected: PID + start time as the only proof (stale/reused PIDs, issue AC); lock only (would report an orphaned tee as an active run).

### D4. Detached runner attribution
`m2t-run` and both `m2t-graphql` phases write `${M2T_RUN_ID:-}` beside `run.sid`, with the session leader's `/proc/<pid>/stat` start ticks. Publish the ID/SID/start tuple atomically as **one** marker after `setsid` (not independently updated files); the marker is ephemeral and the next session replaces it. The CLI passes `-e M2T_RUN_ID` on each runner `exec`. Reconciliation (whether the host lock is free **or held by an orphan**) reports `detached` only when the runner container of the recorded instance returns a matching run ID and a live session leader whose PID **and start ticks** match that marker; check the tuple again after the probe. A process with a reused SID, a stale marker, a different run, a leftover Compose client, or an orphaned tee is not proof. `verification.runner: "alive"` means a runner session was observed, not necessarily that PHPUnit is still executing; retain the last known phase and never claim a test passed. Interrupted-run report capture (D5) also checks attribution before reading runner tmpfs. Docker calls are bounded (`timeout`); failures yield re-verifiable `incomplete` with `verification.runner: "unverified"`. Rejected: harvesting runner exit codes after host loss (needs a durable runner result marker and ownership rules; kept out of v1 — the result stays unknown).

Keep `run.sid` compatible with `m2t-stop` and chain the existing runner EXIT stage cleanup; do not replace it with registry-only cleanup. Publish a separate atomic run/SID/start tuple after `setsid` and successful report reset, before failure-prone selection/READY validation. Leave the completed tuple available for report attribution after session exit, until the next invocation invalidates/replaces it; a retained tuple without a live matching leader never proves activity. Legacy invocations without `M2T_RUN_ID` invalidate attribution rather than inheriting an old run. GraphQL `prepare` and `test` use the same run ID but distinct session identities. A successful `prepare` alone does not prove `test` started. The #11 `test-failure-stage` token and integration `/m2t/out/phase` are diagnostic signals, never substitutes for this tuple or observed exit.

### D5. States and finalization
Terminal mapping **only on observed CLI exit**: `0 → passed`, `130 → interrupted`, any other code → `failed` (with `phase`). Non-terminal: `preparing` (from begin until the runner test invocation), `running` (from `m2t_run_mark_running`), `detached` (query-time only, attributed runner alive). `incomplete` is an unknown result, recorded provisionally with `terminal: false`, `exit_code: null`, and rechecked on every subsequent query: a later verified runner can promote it to `detached`; a late normal finalizer can still commit its observed terminal result. Do not turn transient Docker unavailability into permanent evidence of runner death. `cli.sh::m2t_main` EXIT trap captures `$?` before cleanup, finalizes once, then removes `$M2T_TMP`, preserving the original code even when registry I/O fails. Interruption before the existing INT/TERM trap is installed still exits 130: `m2t_run_begin` installs `trap 'exit 130' INT TERM`, which the command's own traps replace and restore around the runner test exec (they already end with `exit 130`). On interruption finalize makes one bounded, best-effort read of the runner's JUnit/timings only when report provenance for this invocation is established; mark captured reports `partial: true`. When capture fails, leave an explicit absent/unverified reason. Atomic record publication and a separate short-lived record-update lock serialize readers/finalizer/reconciliation; do not use the CLI lifetime lock as an exclusive write lock while the CLI holds it.

On integration, mark `running` immediately before `m2t-run` (which includes platform/database/install preparation); on GraphQL, immediately before `m2t-graphql test` (which includes validation, PHPUnit and hygiene). `phase` is the last observed host phase, or a current, validated runner failure-stage diagnostic; it is nullable/generic when unverified. `running`/`detached` never certify a live PHPUnit process. Capture the original status **once**, pass it to both `m2t_stage_fail` and registry finalization, and preserve `BASHPID` ownership/nested-stage behavior. Restore the begin INT/TERM handler after each command's test-specific trap, rather than leaving post-test collection unprotected. Do not infer success from JUnit, tracer events or READY: GraphQL pass + restore 69 is a failed run with passing counts; PHPUnit 1 + restore 69 stays failed/1, with the original diagnostic and hygiene status retained in output/timings. Keep the current fresh-token marker validation and generic fallback, without promoting it into an authoritative registry status.

### D6. Always-on artifact capture
- Output: `m2t_run_begin` saves fds 1/2 and redirects them through a forwarding tee configured to keep draining and forwarding live output even if its **log file** becomes unwritable (GNU `tee --output-error=warn` or a tested equivalent); log-write failure only warns and marks `output.log` partial/absent. Finalize restores saved fds and waits for the tee processes before hashing. Use a tested EOF/wait mechanism with no inherited pipe writers preventing finalization; preserve test status (never a tee pipeline). An externally killed forwarding process is a distinct failure mode, not proof that lost stdout can be recovered: avoid claiming an intact log and diagnose it in tests. If a writer survives CLI loss, hash only a stable completed copy. Coordination note for #11: host stdout/stderr are pipes; TTY detection must use the saved fd or not depend on host TTY.
- Timings: `m2t_timing_start/record` (common.sh) activate when `M2T_TIMING_FILE` **or** `M2T_RUN_TIMING_FILE` is set and append the same row to each that is set; the direct header/prerequisite/runner-row writes in `cmd_test.sh`/`cmd_graphql.sh` also go to the run file. Inside the runner `M2T_RUN_TIMING_FILE` is unset, so runner behavior is unchanged. Preserve #11's independent stage stack and stderr lines; do not generate duplicate timing rows from stage hooks. User-requested writes keep their current error behavior, registry mirrors are guarded independently.
- JUnit/runner timings: integration always passes `--junit --timings` to `m2t-run` (existing flags). The host streams `/m2t/out/junit.xml` and runner timings into the run dir, then copies to the user's `--junit`/`--timings` path with today's messages and warnings. GraphQL does the same with its existing outputs. Preserve integration's existing reset of phase/JUnit/timings under the **instance lock after successful snapshot and before runner exec** (`cmd_test.sh:96-102` at baseline). Do not move reset/probe before readiness or sync: those early failures return without runner/report I/O or `m2t_record_last_run`; only the new host registry finalizes. An early finalizer must not fetch prior reports. Integration also clears both reports at `m2t-run` session entry before its attribution tuple and failure-prone argument/preparation work.
- GraphQL preserves lock → HTTP stop → services → stopped-HTTP check → interrupted-session stop → sync → prepare → HTTP readiness → test → hygiene ordering. After successful sync and before prepare, guard old reports under that lock; do not add unsafe runner I/O on early service/snapshot failures. **Clear JUnit and `graphql-timings.tsv` at `prepare` session entry, before XML/config validation; at `test` session entry clear only JUnit, before argument/READY checks, never preparation timings.** The delivered runner appends fingerprint/recovery/setup and PHPUnit/hygiene rows to one file (`m2t-graphql:215-362` at baseline). Publish each phase's tuple only after successful reset. Keep #11's failure-stage token reset/validation independent. A failed prepare may yield current partial timings but no JUnit; a failed test validation must not inherit old JUnit. Capture requires reset and matching tuple provenance, not merely a new host directory. Missing/unverified provenance means absent/unverified, with no counts. Preserve existing user report-path diagnostics/error semantics, never export an older report as this run's evidence.
- Counts: parse actual PHPUnit JUnit root/child suites without counting parent and child totals twice (PHPUnit 10 GraphQL child suites need not have counts on the root); if JUnit is absent, truncated or unparsable, `counts: null`, not zero.

### D7. Code identity
Run with `GIT_OPTIONAL_LOCKS=0 git --no-optional-locks -C <worktree>` so the index is never refreshed or written. Anchor `head = rev-parse HEAD`, `branch = symbolic-ref --short -q HEAD`, inspect `status --porcelain=v1 -z --untracked-files=all` and the index stage/mode. Parse NUL-separated rename records and filenames without line splitting, hash working-tree bytes and symlink targets for changed/tracked/untracked paths with a path-safe per-file mechanism (not `hash-object --stdin-paths`, which is newline-delimited); encode names, modes, staged-only changes, deletions and type changes unambiguously. No Git object writes. Include staged changes in the dirty fingerprint even where the on-disk bytes match HEAD; a cached index stage change must not be misreported as clean. Fingerprint = `sha256:` over a canonical, NUL-framed, sorted representation of HEAD + status/index + changed-path contents. Include only paths inside the snapshot scope, excluding `m2t-sync`'s explicit filters (`.git`, vendor/generated/var, integration tmp, integration `src/app/code/Magento`, GraphQL environment exclusions). Check for ignored-but-copied files without storing their names or contents; if present, mark identity `unavailable` with a generic reason rather than falsely claiming an exact code identity or disclosing a sensitive ignored file. Capture before sync, after sync and after execution; if changed, unreadable, or the HEAD/index changes during any capture, mark `ambiguous` with a reason and retain available fingerprints. A post-sync/after-execution equality check cannot prove absence of transient A→B→A edits: never promise a byte-exact snapshot identity for an uncontrolled writer. Record this as a residual risk and require the consumer to treat `ambiguous`/`unavailable` or known external mutation as unpinnable evidence. Repository = `remote get-url origin` with any URL userinfo removed; reject/suppress remote strings that might contain credentials in query/fragment or nonstandard syntax. Capture duration is recorded as `code.capture_ms` (not a timings row). `m2t runs fingerprint [--json]` uses the same algorithm. Vendor remains identified by `vendor_key`.

Resolve the **exact** declared `--junit`/`--timings` host destination paths before any report write and before the first fingerprint; record whether each path existed, and apply one stable exclusion set to all three captures. An in-worktree destination may be excluded **only if it was absent at invocation start, is newly created as this run's declared output, and is not tracked/staged or otherwise a snapshot code input**. Exclude the exact canonical output file only, never a parent directory, source path, similarly named code file, or a pre-existing untracked/ignored file. An existing tracked or non-ignored untracked destination remains fingerprintable; if its content changes, identity becomes `ambiguous`. An existing **ignored-but-copied** destination is also not excluded, but its content is deliberately not hashed (D7): identity is conservatively `unavailable` whether or not it changes; never claim detection or `ambiguous` solely from its content. Check symlinks before excluding (do not exclude a path that resolves to a code input). Store eligible exact paths in the private record for replay, not as new unsanitized public JSON fields; when exporting, local-only absolute paths remain redacted per D10. This prevents self-inflicted ambiguity from a new in-tree report while preserving detection of altered source. `m2t runs fingerprint --run <id>` reapplies that run's recorded eligible exclusions for comparison; plain `fingerprint` has no run context and may differ once output files exist. Neither mode excludes arbitrary paths supplied by the consumer.

Snapshot scope for D7 is the delivered `m2t-sync`/`m2t-snapshot-lib.sh` catalog: exclude root `.git` and `.env`; `src/vendor`, `src/generated`, `src/var`, `src/dev/tests/integration/tmp`; `src/app/code/Magento` only for integration; and, in both scopes, `src/app/etc/env.php`, `src/auth.json`, `src/.env`, `src/nginx.conf`, `src/dev/tests/integration/etc/install-config-mysql.php`, `src/dev/tests/api-functional/config/install-config-mysql.php`. Do not read/hash these runtime files or disclose their contents/names in identity diagnostics. Do not exclude `.dist`, `.sample`, `.template`, `src/app/etc/config.php` or `docker/db/dump.sql`. Reuse the catalog as evidence without changing snapshot/vendor behavior or introducing a second approximate exclusion policy. An ignored excluded runtime file does not make identity unavailable; an ignored **copied** input does.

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
  "selection": {"args": ["app/code/…", "--filter", "AddToCartTest"], "config": "string|null", "adapter": "rancho|null"},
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
- `m2t runs [--json] [--limit N] [--tag k=v]…` (default limit 20, newest first); `m2t runs show <id> [--json]`; `m2t runs export <id> <dest-dir> [--include-reports] [--include-logs]` (dest must not exist or be empty; writes sanitized `run.json` with `export` metadata, artifacts, `SHA256SUMS`); `m2t runs verify <id|dir>` (exit 0 intact / 1 mismatch or missing; 64 unknown); `m2t runs fingerprint [--json] [--run <id>]` (honors `--worktree`; with `--run`, applies only that run's safe recorded output exclusions). Name follows the repo's single-word commands (`status`, `gc`); `runs` avoids confusion with `test` execution.
- `m2t runs` needs Docker only for reconciling a non-terminal record; terminal-only queries work without Docker.
- `m2t gc --runs-older-than <duration>` reuses `m2t_parse_duration`; removes terminal runs whose `finished_at` is older, taking each run lifetime lock with `flock -n` (skip if held), then its update lock and rechecking terminal/age before deletion. Plain `gc`, `down`, `reset` never touch `runs/`.

### D10. Sensitive data and log policy
`run.json` never stores env values outside the allowlist, `COMPOSER_AUTH`, `M2T_COMPOSER_AUTH_FILE`, unsafe remote strings or arbitrary raw PHPUnit options/values. Record recognized safe relative test-path selectors and a `--filter` value only when it matches a bounded test-identifier allowlist (`^[A-Za-z_][A-Za-z0-9_\\]{0,127}$`); otherwise use `[redacted]`, without a raw or digest copy of the unsafe value. Preserve option names, but redact other arbitrary option values and `--config` paths. This is honest evidence of selection, not a claim that redacted values prove exactly which tests were selected. Do not put raw diagnostic text containing env values in `verification.reason`; use fixed reason codes. Directories `0700`, files `0600`; exported directory/files also private regardless of umask, including a pre-existing empty destination. No symlink traversal in run directories or export destinations, no arbitrary `run-id` path traversal; use atomic temporary writes under the same private directory. `output.log` (including GraphQL service diagnostics) and JUnit testcase names/output can contain credentials or customer data; treat **both** as sensitive, do not export either by default. `timings.tsv` and sanitized `run.json` are the default portable bundle; an explicit `--include-reports` opts into JUnit and `--include-logs` opts into logs, each warning that contents are unredacted and need manual review. Verify checksums only for included artifacts, mark excluded ones explicitly, and do not include local absolute report paths or host/worktree paths in the exported metadata (preserve typed fields as `null` and document redaction). Never claim export is safe to publish automatically. Resolved from issue #12 (translated: review sensitive content) and my-ai-skills #31 (translated: do not publish by default).

### D11. Portable checksum boundary
Build the sanitized exported `run.json` and selected files first, then compute `SHA256SUMS` over **that exact exported `run.json` and every included artifact** (including timings; logs/JUnit only when opted in). The manifest itself is not listed, avoiding a circular hash. Maintain a local `SHA256SUMS` under `update.lock` when a stable `run.json` is published or reconciled, including that file and completed local artifacts; a non-terminal growing log is not stable and local verification must not return a successful integrity verdict for an in-flight run. A crash between JSON and manifest publication may leave a mismatch: report verification failure/unknown, not success. Both `runs verify <dir>` and `runs verify <id>` must require and validate `run.json` and its manifest entry **before trusting or interpreting metadata**, reject missing/duplicate/unsafe manifest names and any declared-present completed artifact not covered by the manifest, and fail with exit 1 for missing/modified metadata or artifacts. SHA-256 detects inadvertent corruption/tampering **relative to an unmodified manifest**, not authenticity: anyone able to rewrite both manifest and files can forge a consistent package. No signature, trusted publisher or upload is introduced in this issue. Consumers verify the bundle and separately enforce trusted origin/current-code and their own sufficiency gates.

### D12. Telemetry I/O failure under `set -euo pipefail`
Registry setup, lock open/acquisition, log-file write, timing mirror, JSON/record write, hashing, registry report copy and finalization are best-effort telemetry; a failure issues a bounded warning and marks the run unavailable/partial where possible, never changes the original `test`/`graphql` exit code or blocks test execution. Guard every telemetry operation explicitly against `errexit`, `nounset` and pipe failure; a log-write failure must not kill the forwarder or close PHPUnit stdout (D6). Do not rely on an EXIT trap that can fail before releasing fds or deleting `$M2T_TMP`. Capture `$?` at trap entry, disable recursive traps, restore saved stdout/stderr, perform guarded cleanup, and exit with that captured code. If `runs/` cannot be created or flock acquired, skip registration for this invocation with a warning; do not emit an ID that cannot be queried or claim that the run passed verification. Keep existing failures of **user-requested** `--junit`/`--timings` writes and test preparation behavior unchanged, rather than relabeling them as optional registry I/O. If only later telemetry fails, retain the last truthful record with an explicit missing/partial reason when writable; otherwise the CLI result remains authoritative and missing evidence is reported as unavailable, not forged success.

## Expected touched files (for serialization with #11/#14/#13)

| File | Change | Overlap |
|---|---|---|
| `skills/m2t-integration-tests/scripts/lib/run_registry.sh` | new: begin/mark_running/finalize, identity, JSON, reconcile | none |
| `skills/m2t-integration-tests/scripts/lib/cmd_runs.sh` | new: `runs` subcommands | none |
| `skills/m2t-integration-tests/scripts/m2t`, `tests/cli/helpers.bash` | add libs to source list | low |
| `lib/cli.sh` | dispatch `runs`, usage text, EXIT trap chains stage cleanup and registry finalize with original status | #11 merged; preserve stage ownership |
| `lib/common.sh` | timing helpers mirror to `M2T_RUN_TIMING_FILE`; stage helpers stay independent | #11 merged |
| `lib/cmd_test.sh` | parse `--tag`; begin after validation; identity after `m2t-sync`; mark running; `-e M2T_RUN_ID`; always `--junit --timings`; collect into run dir | **#11, #14** |
| `lib/cmd_graphql.sh` | same hooks | **#11, #14** |
| `lib/cmd_gc.sh` | `--runs-older-than` | none |
| `runner/bin/m2t-run`, `runner/bin/m2t-graphql` | publish run/SID/start-ticks attribution marker | **#11** (PHPUnit invocation), #13 none |
| `tests/cli/runs.bats`, `tests/cli/run-registry.bats` (new) | coverage | none |
| `README.md`, `skills/m2t-integration-tests/SKILL.md` | docs | low |

Not touched: `instance.sh`, `vendor.sh`, `m2t-sync`, `m2t-snapshot-lib.sh`, `m2t-vendor-build`, PHP tracer, compose files, `cmd_status.sh`, `cmd_down.sh`, `cmd_reset.sh`. #11/#13/#14 are merged and incorporated by normal merge. No dependency wait remains for this producer; future base changes require refresh/reconciliation and exact-SHA validation/review, never a forced rewrite of published history. Additive hooks preserve delivered ordering, phase cleanup and isolation, not merely clean Git mergeability.

## Risks / Trade-offs

- [tee changes host stdout to a pipe; stdout/stderr interleaving in `output.log` may differ slightly from the terminal] → live passthrough unchanged; documented; #11 notified via the coordination note.
- [Finalize after SIGHUP/SIGTERM before traps] → begin installs INT/TERM trap; SIGKILL is covered by reconciliation (`incomplete`).
- [Large logs fill disk] → explicit `gc --runs-older-than`; documented; no automatic deletion (issue asks for explicit retention).
- [Fingerprint cannot prove a concurrent A→B→A modification or identify ignored-but-copied content] → mark ignored-but-copied snapshots `unavailable`, document the window and require a stable writer/immutable checkout for consumer proof; vendor via `vendor_key`. Only a newly created declared report destination is excluded; pre-existing and tracked paths remain evidence.
- [Always-on JUnit for integration adds `--log-junit` overhead] → small XML write; measured once in the live smoke and reported.
- [Runner script edit changes the local image hash and vendor key once] → expected for any runner change; noted in PR.
- [Docker inspection during reconcile hangs] → bounded `timeout`, result `unverified`.
- [Concurrent queries reconciling the same record] → short-lived separate record-update lock for queries and finalizer; CLI lifetime lock is not acquired for writing; `run.json` replaced atomically (`mv`).
- [Stale runner report on early failure] → clear before eligible phases and require this invocation's marker and reset provenance; an inaccessible runner produces `absent/unverified`, never a false JUnit count.
- [An orphaned tee or Compose client holds the lifetime flock] → only an independently verified live runner yields `detached`; otherwise report provisional `incomplete` with orphan source.
- [Disk full or telemetry lock/tee failure] → guarded best-effort registry path and original exit status; missing evidence is explicit. SHA256SUMS detects changed metadata relative to its manifest, not deliberate forgery of both.

## Migration Plan

Additive. Existing `instances/*.last-run`, `m2t status`, `--junit`, `--timings` unchanged. Runs before this release have no records. Rollback = revert; `runs/` is inert for older versions and can be deleted manually.

## Test matrix (risk-based)

| Scenario | Acceptance criterion / risk | Layer | Test |
|---|---|---|---|
| Passing and failing stubbed runs (integration + graphql) without report options | AC1, T1: distinct records, state, exit code, artifacts | CLI Bats (stub docker/compose) | new `run-registry.bats` |
| Same with `--junit/--timings` | AC1, AC7: user paths unchanged, run copies | CLI Bats | new + existing `timings.bats` unchanged |
| Pre-existing runner JUnit, then failure before service/runner start (integration and GraphQL prepare) | AC1, AC5: no stale report/count attributed to new run | CLI Bats with stub runner tmpfs | new `run-registry.bats` |
| Modify tracked/untracked file on same HEAD; staged-only change; rename/deletion/symlink and newline path; clean repeat; non-git dir; index mtime unchanged | AC2, T3, read-only worktree | CLI Bats with temp git repo | new |
| In-worktree new declared output; existing tracked/non-ignored untracked output changed; existing ignored-but-copied output changed | AC2/AC7: new output alone stays stable, monitored input changes → `ambiguous`, ignored copied input → `unavailable` without content hash | CLI Bats with temp git repo | new; compare `fingerprint --run <id>` |
| GraphQL `prepare` followed by `test`, with old JUnit/timings in runner tmpfs | AC1/AC5: final timings include this run's preparation and test rows, neither old rows nor old JUnit | CLI/runner Bats with stubbed output | new `run-registry.bats` + runner case |
| Tree changes between pre/post snapshot or after snapshot during PHPUnit; ignored-but-copied file | concurrent change / false identity risk | CLI Bats (stub `m2t-sync` or runner mutates file) | new |
| Exit 69 in services; exit 130 via trap; exit 1 with JUnit counts | AC5 | CLI Bats | new |
| Lock held + PID alive → running; orphaned tee/Compose holds lock but no proven runner → incomplete; with matching live runner → detached; free + no runner → provisional incomplete, then runner returns → detached; Docker unavailable → unverified | AC3, AC5, T4 (logic) | CLI Bats (background holder, stub docker exec) | new |
| PID reused / stale lock file | AC3 | CLI Bats (record with live unrelated PID, unlocked) | new |
| `down`/`reset`/`gc` keep `runs/`; `gc --runs-older-than` prunes only old terminal | AC4, retention | CLI Bats | new + existing `gc.bats` |
| Export default excludes logs **and JUnit**; opt-in reports/logs; `SHA256SUMS` covers `run.json` and included artifacts; tamper JSON, local or moved export, or artifact → verify 1; symlink destination rejected | AC6, T5 | CLI Bats | new `runs.bats` |
| Registry unwritable, disk full, lock open failure or tee dies under `set -euo pipefail` | AC5/AC7: warning/missing evidence, unchanged test exit/output; user report-path behavior unchanged | CLI Bats (stub failures) | new `run-registry.bats` |
| Credentials/env/remote userinfo/unsafe selectors and paths absent; dir mode 0700; invalid or secret-looking tag exit 64 | AC6 | CLI Bats | new |
| `runs show --json` validates (`php -r json_decode`), schema fields/types | contract v1 | CLI Bats | new |
| Runner publishes atomic attribution tuple and stale SID/start rejected | D4 | runner Bats (`tests/runner`) | extend existing |
| Existing suites `tests/run.sh` (runner + cli) | AC7 regression | Bats | existing, must pass |
| Non-TTY stdout/stderr passthrough with registry tee; stage EXIT on bare failure, nested restore and interruption; missing tracer payload at real guards | AC7 / #11 preservation, no duplicate stage failure or lost native diagnostics | CLI/runner Bats + real PHPUnit fixture | extend `progress.bats`, `graphql-command.bats`, `tests/runner/live-progress.bats`; retain `tests/live/live-progress.sh` real guards and rerun with candidate image |
| GraphQL empty/skipped-only guard 64; JUnit pass + restore 69/DIRTY; PHPUnit 1 + restore 69/DIRTY; stale/missing stage token | AC5/AC7: final status is whole-run status, counts do not override failure; stage marker cannot prove liveness | CLI Bats for registry result/marker handling, real isolated GraphQL for guard/restore | extend `graphql-command.bats` and new registry cases; final live proof on dedicated source, faults only in disposable runner |
| Sole AMQP cookie failure recovered once; unrelated service failure 69; unreadable snapshot 78; excluded runtime file change | AC2/AC7 / #13/#14 preservation | existing CLI/runner Bats + small registry assertions | retain `readiness.bats`, `snapshot.bats`, `timings.bats`; assert no early runner/report I/O, no last-run update, host record truth and catalog identity scope |
| Real run passes/fails, Ctrl-C, `down`, record + artifacts survive; SIGKILL host CLI then reconcile (T2/T4) | AC4/AC5 end-to-end | live isolated | new `tests/live/run-registry.sh <candidate-image> <Magento worktree>` (Docker; run once on final candidate, not in planning) |

### Acceptance / scenario traceability (planning, not executed proof)

AC numbers follow the seven live issue #12 checkboxes in order; T numbers are its five scenario rows. Tests listed as new remain implementation work, not claimed PASS.

| Issue criterion | Spec requirements / scenarios | Tasks / proving boundary |
|---|---|---|
| AC1 records with/without reports | Per-execution record; artifacts; GraphQL combined timings; truthful result | 1.1–1.3, 2.2–2.4, 3.1; CLI Bats pass/fail/both options, runner resets/attribution |
| AC2 dirty same-HEAD identity | Code identity; concurrent changes; runtime exclusions and output-path scenarios | 1.4, 3.4; temp Git repo and snapshot mutation Bats, no index/runtime writes |
| AC3 verification source/time; no stale active | Verified state; reconciliation; versioned contract | 1.1–1.2, 2.4, 3.1–3.2; actual host lock holders + runner probe stubs, final live T4 |
| AC4 survives instance removal | Retention independent of instances | 3.5, 4.3; lifecycle Bats and real isolated down, only terminal explicit prune |
| AC5 fail/interrupt/abrupt loss truth | Truthful result; reconciliation; GraphQL guard/restore precedence | 1.2, 2.2–2.4, 3.2, 4.3; CLI/runner fault tests and final live T2/T4 + GraphQL restore |
| AC6 secrets/access/export | Sensitive data; portable export/integrity | 1.1, 1.4, 3.3; permissions, redaction, moved/tampered bundle Bats; opt-in sensitive content |
| AC7 output/status/isolation/locking | Existing CLI preserved; no relaxed #11/#13/#14 contracts | 1.2–1.3, 2.1–2.4, 4.2–4.3; existing complete suites, real progress/guard smoke and isolated GraphQL |
| T1 pass + fail | Distinct IDs and original exit, independently collected reports | 2.2–2.3, 4.3; CLI and representative real integration/GraphQL |
| T2 interrupt + remove instance | 130 observed vs unknown abrupt exit, partial artifacts survive | 1.2, 3.5, 4.3; isolated live cancellation/down |
| T3 edit without changing HEAD | Dirty fingerprint differs; exclusions do not hide inputs | 1.4, 3.4; temp Git Bats |
| T4 host gone / runner active / later gone | Matching live tuple → detached; then re-verifiable incomplete, no harvested success | 2.4, 3.2, 4.3; lock/probe Bats and SIGKILL live |
| T5 moved exported evidence | Manifest covers exported JSON + included artifacts; no original path dependency | 3.3; moved export Bats + verify/tamper |

### Commands, prerequisites and handoff gates

Focused feedback: `tests/run.sh tests/cli/run-registry.bats tests/cli/runs.bats tests/cli/progress.bats tests/cli/readiness.bats tests/cli/timings.bats tests/cli/graphql-command.bats tests/runner/live-progress.bats tests/runner/snapshot.bats`. Final required Bats: `tests/run.sh` (runner + cli; no discovery narrowing). Retain every check in `.github/workflows/runner-image.yml`: its exact Docker ShellCheck invocation (including exclusions), `python3 -m unittest discover -s tests/benchmark -p '*_test.py'`, `tests/image-smoke.sh m2t-runner:dev`, benchmark PHP lint and Compose no-host-ports rendering. No workflow edit or speedup claim is in scope.

Final live commands: `tests/live/live-progress.sh <candidate-image>` (existing real guard fixture, no Magento dump) and new `tests/live/run-registry.sh <candidate-image> <pinned fixture worktree>` (includes the registry matrix and representative GraphQL guard/restore boundary). Build the image from the final candidate, record its ID and source SHA. Use a dedicated **clean** Magento checkout at an immutable recorded SHA, never the dirty original consumer checkout, and isolated integration instance / `--sandbox-id` for GraphQL with recorded mount/source. The owner's confirmation recorded in #11 comment-6701519330 covers reuse of the same consumer test dump for this local isolated test purpose; do not require repeated consent for that unchanged input and purpose. Record and verify the dump identity; this authorization is not independent certification of sanitization and does not cover production access or a different input/purpose. Never substitute stub-only proof for the real live gate. Composer auth only through the supported builder, cold-cache only; no credentials in commits/log exports.

Fault wrappers for pass + restore failure and earlier assertion + restore failure affect only the disposable runner/test copy; never mutate the mounted source, DDEV or production. Restore/quarantine is the sandbox's authoritative state, distinct from the registry verdict. Capture logs/XML/TSV, run JSON/manifest, source cleanliness and instance-scoped teardown; serialize this writer/test environment. Cold setup is potentially minutes, warm reuse materially different; prior #11 wall times are historical, not #12 benchmarks. Measure actual fingerprint capture cost and one comparable always-on-JUnit overhead sample when feasible, disclose setup/cache and clock limitations, and never claim speedup from incomparable/negative wall-clock fields. After two no-progress failures diagnose environment vs test vs application before retrying; do not skip final gates.

Planning used the installed official `openspec-explore` and `openspec-propose` skills plus OpenSpec 1.16.1 `list/context/status/instructions/validate` CLI, reusing this existing change. No slash-command dispatcher or Apply execution is claimed. The CLI's `isPlanningComplete` means artifact presence, not independent approval. Publish the exact docs-only proposal SHA and strict validation result; status stays **SPECIFIED / READY FOR PLAN REVIEW** pending a new independent reviewer on that SHA. The coordinator records approval only after that review and revalidation; only then may a fresh `apply-issue` session take this same worktree. Old review comment-6623015046 remains history, not approval of the reconciled revision.

Resume audit/Explore: READY FOR EXPLORE → READY FOR PROPOSAL. Definition of Ready: objective, observable scope/non-goals, current code/reuse points, states/errors/schema, privacy/ownership, concurrency/compatibility, tests and dependency order are specified above; no unresolved material producer decision was found. Localization is N/A (English CLI, no new localization layer); destructive migration is N/A (additive host history, explicit terminal-only GC). Live #12 and all comments were refreshed, no PR exists for its branch; #14 and #11 are closed, PR #18 is merged, and #11 kaizen is NO PROCESS CHANGE. Evidence: [old plan review](https://github.com/rocker-code/m2t/issues/12#issuecomment-6623015046), [independent #11 final audit](https://github.com/rocker-code/m2t/pull/18#issuecomment-6701915586), [merge](https://github.com/rocker-code/m2t/pull/18#issuecomment-6701921236), [kaizen](https://github.com/rocker-code/m2t/issues/11#issuecomment-6701928371). Those are dependency evidence, not tests of this unimplemented registry. Official planning artifacts remain four complete files, with all implementation tasks unchecked; no new change or workflow instrumentation was introduced.

## Open Questions

None blocking for the producer. Any consumer-specific mapping after M2T merges needs a final `contract-handoff`; do not silently add a state, change field meaning or expose an unsafe field within v1.

## Consumer handoff boundary (design review, not final freeze)

| Consumer scenario | Producer operation/fields | Authoritative fact and enforcement | Dependency |
|---|---|---|---|
| my-ai-skills #31: bind evidence to code/selection and verify a portable handoff | `runs show <id> --json`: `code`, `selection`, `environment`, `counts`, `artifacts`; `runs export`/`verify`; `fingerprint --run <id>` | Snapshot captures before/after and after execution, omitting only newly created declared output; SHA256SUMS includes exported metadata and present artifacts (integrity, not authenticity or test sufficiency); sensitive reports require opt-in | Final freeze against merged M2T #12; consumer chooses its own transport and checks its canonical #35 fingerprint, not byte-for-byte equality with M2T's distinct algorithm |
| my-ai-skills #32: verify state rather than container presence | `runs show <id> --json`: `state`, `terminal`, `verification`, `times`, `exit_code`; `--tag workflow_run=…` | Host lifetime lock + CLI start identity, **separately proven** runner ID/SID/start identity, or witnessed CLI exit; orphan flock without runner yields unknown | Final freeze against merged M2T #12; `incomplete` and `detached` never imply success; state observation is not evidence-integrity approval |
| M2T #15: associate individual executions | `run_id`, `kind`, `tags`, stable v1 schema | Registry owns each execution, not a grouped workflow verdict | Grouping remains #15, after #12 lands |

No consumer code or workflow policy is changed here. Field-level mapping is provisional until implementation and final freeze; absence of a mandatory field or a changed meaning blocks only the dependent adapter.
