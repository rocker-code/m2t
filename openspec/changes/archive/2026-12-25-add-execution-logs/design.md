# Design

## Context

See [proposal.md](proposal.md). At `eb4360b2ce883469dfc382162bbc71a12766618f`, `skills/m2t-integration-tests/scripts/lib/` has two capture paths. `run_registry.sh` publishes private run metadata before preparation. `output_capture.sh` creates a log immediately but publishes `result` only after drain. `cmd_runs.sh` can reconcile state and `cli.sh` normally installs execution cleanup. Neither belongs in a log read.

## Goals / Non-Goals

**Goals:** One local, read-only selection across both stores, constant-size read buffers and a reader lifetime independent of the producer. Keep #46's bounded returns and #39's public CLI guidance.

**Non-Goals:** No new history service, schema migration, aggregation, container or Magento logs, streaming of reports or metadata, automated interpretation, redaction, export, retention, dashboard or agent detection.

## Decisions

1. **Separate dispatch.** In `cli.sh`, after global option parsing and before temporary state or EXIT traps, dispatch `logs` to an isolated host Python 3 standard-library helper `lib/logs.py`. Pass the explicit selector flag separately from its value. Validate one optional ID and exact options before I/O. Use existing CLI conventions: 64 for usage or unknown ID, 65 for invalid worktree, 1 for unavailable selection or read failure, 130 for Ctrl+C. Keep diagnostics short, in English, without raw untrusted values, tracebacks or required ANSI.

2. **Use published start information.** Under `${XDG_STATE_HOME:-$HOME/.local/state}/m2t`, match the entire producer ID: `run`, `unit` or `exec` followed by `-YYYYMMDDTHHMMSSZ-` and eight lowercase hex digits. Derive the store and fixed filenames locally. Never evaluate records or trust stored artifact paths.

   | Store | Authoritative selection inputs |
   | --- | --- |
   | `runs/<id>` | Read the atomic local `run.json` as data. Check `schema=m2t.run`, version 1, matching `run_id`, `kind` (`integration` for `test`, or `graphql`), `code.worktree` and `times.created_at` in UTC milliseconds. No `runs show`, liveness probe or final manifest verification. |
   | `executions/<id>` | Add a private, atomically renamed selection file beside `output.log`: matching ID (includes kind), canonical root and initial `M2T_OUTPUT_STARTED` epoch milliseconds. Keep `result` and Docker ownership receipts independent. No arguments, environment dump or credentials. |

   Publish via `output_capture.sh` after capture begins: `cmd_unit.sh` already has `M2T_WORKTREE`; `cmd_exec.sh` must retain early failure capture and bind only the `M2T_EXEC_PROJECT` resolved by `m2t_exec_project`, before further preparation. Never infer it from inherited variables. Keep exact unselected `exec -- php -v` project-free and exclude `cmd_batch.sh`'s `dependency-preparation`. Missing time disables automatic selection; preserve a known root for conflict checks. Publication failure gives a bounded warning and leaves ID access and native status intact. Existing log/receipt failures still follow #46.

3. **Select once.** An ID alone works outside a project. With a known association, reject any conflicting explicit selector. Legacy absence permits ID lookup without claiming a worktree; malformed, unsafe or contradictory metadata cannot serve as a legacy bypass. Without ID, resolve the selected directory physically using `project.py`'s nearest configured root and Git boundary conventions (including linked worktrees); support `cmd_exec.sh`'s standalone Composer root and `src/` layouts. Allow exact canonical root selection for custom non-Git projects even without a root manifest. Never cross a nested checkout, use a path prefix as ownership, require initialization or consult the environment catalog. Fail on ambiguity.

   Compare exact canonical roots and choose the maximum `(start in epoch milliseconds, ID)` across eligible entries. The ID breaks ties deterministically; mutable mtimes and second-resolution names cannot establish recency. Open only the winner's log. Failure there ends the request.

4. **Pin the private file.** Walk absolute paths component by component using directory descriptors and no-follow opens, following the safety pattern in `project.py`. Check ownership and safe permissions on M2T storage, private ID directories and owner-only regular metadata/log files. Reject special files without blocking, unsafe links and identity changes. Limit metadata reads. Save the log descriptor, device/inode and initial EOF. Scan backwards in blocks for the requested suffix and copy through that boundary as bytes, accounting for a missing final newline. With follow, continue from that exact offset and flush new bytes promptly, even after producer exit. Recheck the full path, access and file identity regularly, including at idle EOF; fail on loss, replacement or detected shrinkage. A bare `tail -f` can keep reading an unlinked file; reopening by name can switch targets. Never signal or clean a producer.

5. **Ship one interface.** Add the helper to the exact inventory in `scripts/distribution.py` and regenerate `scripts/install.sh` and `scripts/update.sh` with `python3 scripts/render-bootstrap.py`. The releases observed at planning (`v0.2.2`, `v0.1.0`) have no assets, hence no earlier approved public package inventory to migrate. Recheck before changing the list; preserve supported `--version` selections and strict package verification. Confirm actual CLI syntax before updating examples.

## Risks / Trade-offs

- Private output may include secrets or control bytes → keep raw bytes solely on requested stdout, warn about disclosure and distinguish human follow from bounded failure diagnosis throughout the distributed guidance.
- A partial log, absent clock or interrupted writer can mislead callers → require reliable association and time for automatic selection; report only reader status. Preserve unknowns and existing run verification semantics.
- Synthetic process tests can hang or signal the wrong process → isolate process groups, ensure the reader receives SIGINT, synchronize on observable events with deadlines, and reap only fixture-owned processes.

## Verification and preflight

All evidence is pending. Reuse `tests/cli/helpers.bash` with isolated HOME/XDG and synthetic files; disable its default credential fixture for offline reads. Add reader cases in `tests/cli/logs.bats`. Use no personal logs or operational follow.

| ID | Acceptance and boundary | Focused proof |
| --- | --- | --- |
| T1 | Both stores, channels, no execution dependencies | Reuse `runs.bats` publication and real `unit.bats`/`exec.bats` capture fixtures. By ID, tail two lines for all four, check stderr identity/path, immediate exit, unchanged evidence and no Docker calls. |
| T2 | Selection and early metadata | Interleave two roots, nested CWD and explicit selection, inverted mtimes and equal starts. Check in-progress unit/exec, custom Composer root, conflicting ID, legacy, independent preflight, clock/publication failure and batch exclusion (`groups.bats`). |
| T3 | Pinned follow and Ctrl+C | Bounded local producer fixture: empty and populated logs, both flags, new competing run, bytes before producer finishes, reader 130 and verified later producer write. |
| T4 | Fail closed | Reject invalid/unknown IDs, paths, options, negative/missing N, no match, invalid metadata, FIFO, unsafe modes/links including ancestors, missing newest log and removal, replacement, access loss or truncation during follow. Check no fallback, creation or leaked sentinel. |
| T5 | Exact and finite output | Check default 100, zero with and without follow, partial last line, original bytes, concurrent appends and completed failed producer. Compare output files byte-for-byte. |
| T6 | Policy and installation | `help.bats`, `tests/installer/{agent_guidance,package,bootstrap,distribution}_test.py`: verify separate examples, prohibitions and installed skill paths, installed bounded read with synthetic evidence, exact tracked inventory and generated parity. |

Retain summary, status, capture failure and report assertions in `tests/cli/{progress,graphql-command,run-registry,unit,exec,groups}.bats`. Before broad runs verify discovery, fixture cleanup, actual tools and isolated image tags: `tests/run.sh` builds `m2t-runner:dev` and `m2t-test:dev`, mounts this checkout at `/code:ro` and defaults to `tests/runner` and `tests/cli`. `tests/Dockerfile` supplies Bats 1.11.1 and Python 3. Composer locks are test fixtures; no root dependency install or Magento sandbox is needed. See tasks for repository checks.

## Migration Plan

Ship the reader, selection writer, guidance and package inventory together. No historical rewrite. A rollback restores the previous code and inventory together; previous versions ignore the extra private metadata.
