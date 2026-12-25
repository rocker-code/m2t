# Design

## Context

See [proposal.md](proposal.md). At `f6438b3d1eac65723dd217ef4bca176327ac1ed4`, `skills/m2t-integration-tests/scripts/lib/` contains the execution stores and lifecycle coordinator. `cmd_gc.sh` can collect whole environments, unused vendors or run history. `down` can destroy databases. Neither operation can be applied to a delivery's list of individual containers.

`cmd_exec.sh` normally uses a persistent PHP generation. Its project-bound `--write`, `--git` or interactive path runs one `exec-tool` with `--rm`, an invocation lock and a temporary cidfile. Docker can create the container and write the ID before starting it. If launch and immediate cleanup fail, a real inactive container can remain. The frequency of this failure is unknown. The #36 receipt tracks volumes and may disappear at finalization. `unit`, default noninteractive `exec`, project-independent `php -v` and unattributed preparation helpers are unsuitable targets.

In `scripts/compose/instance.yaml`, integration search has its own private network attachment and dedicated local data volume. `run_registry.sh` already records `environment.search`. The same healthy container can serve several runs. A terminal record, free lock, container ID or `.last-run` timestamp alone cannot distinguish an old delivery from the current user.

## Goals / Non-Goals

**Goals:** Keep the unit of authority to one immutable resource for one recorded use. Bound each decision and make an identical retry safe after partial progress. Reuse existing ownership, lock and startup paths.

**Non-goals:** No name-based sweeper, generic service selector, new agent scheduler, retention policy, historical backfill, changed normal cleanup or multi-service suspension. Keep the runner and its tmpfs, AMQP, Valkey, GraphQL HTTP/jobs, E2E and shared MariaDB running as found. GraphQL has a separate HTTP/hygiene lifecycle; shared consumers need additional activity proof. Integration alone provides a useful memory release with a verifiable restart.

## Decisions

### 1. Dispatch before any side effects

In `cli.sh`, handle `gc selected` like `logs`, before `M2T_TMP`, traps or state creation. Enter a distinct selected operation of `lifecycle_gc.py` with isolated host Python and no bytecode. Keep the legacy parser and collectors separate. Parse the whole request before any discovery; require exact flag names, typed public IDs (`exec-` or `run-` followed by `YYYYMMDDTHHMMSSZ-` and eight lowercase hex digits), unique selectors, nonempty list and explicit mode. Resolve the current root or the global `--worktree` as a single canonical root. Never infer a latest invocation or fall back when the root is missing.

Example from the selected root (shell variables come from summaries):

```sh
m2t gc selected --remove-exec "$exec_id" --stop-search "$run_id" --dry-run --json
m2t gc selected --remove-exec "$exec_id" --stop-search "$run_id" --yes --json
```

Use one internal decision per target for text and JSON. For example:

```json
{"mode":"apply","results":[{"id":"exec-20261225T120000Z-1234abcd","action":"remove-exec","status":"removed","reason":"verified"},{"id":"run-20261225T120010Z-89abcdef","action":"stop-search","status":"preserved","reason":"superseded"}]}
```

Use fixed codes: `verified` for eligible/completed actions, `not_found` for verified absence, `already_stopped` for a verified repeat, `busy`/`active` for current use, `unsupported`, `unproven`, `conflict` or `superseded` for refusals and `inspection_failed`, `action_failed` or `unconfirmed` for errors. The [lifecycle delta](specs/test-job-lifecycle/spec.md) defines status and exit precedence. Keep bounded errors on stderr; avoid raw Docker responses, paths, argv and logs. Even an unavailable root or daemon gets a decision for each syntactically valid target. Never infer success from an empty or failed inspection.

### 2. Use the GC lock and revalidation discipline per target

Start from a bounded, read-only lookup in the private state root. Reuse `logs.py` safe reads and `environment.py` identity/ownership checks (including custom project roots). Reject symlinks, unsafe owners or permissions, malformed, truncated, duplicate or conflicting fields, mismatched namespaces and changed project identities. Use only validated IDs to form paths. Bind Docker observations and actions to the same server identity; a different context/server cannot prove absence.

Adapt the existing GC coordinator's select → lock → re-read → revalidate sequence using the existing-file opens in `lifecycle_cli.preview_locks`. Require the relevant locks to exist. Take nonblocking exclusive locks in producer order: exec token or run lifetime, worktree admission, exact tool/integration environment, then run update lock where applicable. Release per target. Check the same files and identity again under lock, including cancellation/deletion records. This synchronizes with #36 recovery, scope users, teardown and `gc --runs-older-than`. Do not call `collect`, the destructive catalog plan, `ensure`, run reconciliation, vendor resolution, image builds/pulls or admin clients. Preview takes the same decisions with only read-only probes; create no locks, scratch, helpers or plan files.

For confirmation repeat mutable checks immediately before the operation and hold locks through bounded verification. On contention preserve; on lost authority preserve; on backend failure or unknown result report failure and allow a new observation on retry. No cross-target transaction or rollback. A new holder of the same tool scope blocks removal during use; a later completed tool invocation cannot adopt an earlier unique helper.

### 3. Keep the Docker-issued helper identity in the execution store

Use the `output_capture.sh` private `executions/<exec-id>` directory. At the project helper launch boundary in `cmd_exec.sh`, under its existing locks, atomically record the ID, tool environment digest, canonical state namespace, daemon ID, token, role and immutable image ID; direct Docker's exclusive `--cidfile` into that private directory. Retain the ID through finalization. Keep `--rm` and current catchable-exit cleanup. A failure to publish optional attribution must leave the normal safe temporary cidfile path available, preserve the tool outcome and make that execution ineligible. Never reconstruct a missing ID from labels. Keep `selection`, `result`, `output.log` formats intact; require the matching completed result and project selection. Distinguish known persistent/preflight paths from missing or incomplete evidence using the producer's private classification.

Match the full Docker ID, exact generated name, `m2t.kind=exec-tool`, namespace, invocation, image and disposable settings. Use exact filtered listings including stopped containers to detect collisions and positive absence. A same-name replacement is a conflict. Only `created` or `exited` with no process and no paused, dead, restarting or removal state qualifies. Use ordinary container removal by full ID, without force or volume flags; verify it disappeared. Leave any released scratch volume to the existing receipt, reference and grace checks. Do not reuse the producer's force-cleanup function for delayed collection.

### 4. Separate the right to stop from proof for restart

Keep **one** private atomic `search-use.json` beside the integration environment's `ownership.json`. Store the environment digest, daemon, verified search identity (image/settings, container, network and backing digest), Docker start identity and a nullable eligible run ID. A run record alone cannot detect completed reuse or survive history pruning. A timestamp alone can miss two admissions in one clock tick.

- On every integration admission in `instance.sh` (including `cmd_batch.sh` and inherited children), clear any existing eligible ID under the scope lock **before** `m2t_sql_activity` or search preparation can fail. Retain the service facts. Abort reuse if existing authority cannot be safely invalidated. Create no new file on fresh admission: `search_service.prepare` requires an empty application with only `ownership.json` before first provisioning.
- After existing healthy `m2t_search_service check`, publish verified facts under lock. Only a standalone test can name its run as a candidate. Require a matching terminal, final, passed, zero-exit integration run before any stop. A batch never grants stop authority. Missing or incomplete publication cannot grant it. Keep the service facts when the ID is cleared; ordinary environment retirement archives the record with its owner.
- For a stop, verify the selected private run and `run.json` integrity against its final manifest under the run locks, worktree, `environment.search` and current admission. Cross-check `database-operation.json` using the existing local validation against the owned database receipt: same invocation, published success, runtime and image. Reject pending operations or deletion. Check the exact runner with `integration_operation.runtime`, the existing application activity guards and the read-only orphan client check in `database_sql.assert_clients_quiet`. Missing, changed or busy consumers fail closed. No SQL, repair, administrative container or new service is needed to check search.
- Reuse `search_ownership.observe`, image inspection and `environment_lifecycle` checks. Require the original Minimum configuration, unchanged start, private network ID and expected peers, no published ports or foreign consumers, exclusive `minimum-v1` volume and identical backing digest. Refuse missing or replaced backing. Return `already_stopped` for the verified inactive `exited` service. Only a healthy running service qualifies for graceful termination by exact CID, with a bounded wait and no escalation to forced kill. Verify the same stopped CID, inactive state and intact backing. A timeout or uncertain stop is `failed/unconfirmed`; a later observation may prove `already_stopped`.
- On reuse, `search_service.prepare` and the pre-start check compare durable facts even if the run has expired. If Docker clears `NetworkID` on exit, admit a missing endpoint only for this verified exited integration CID, still configured for exactly the original private network with matching independently inspected ID, labels, peers and backing. Reject contradictory endpoints. Keep existing created-container handling and all other scopes strict. Use `m2t_instance_up`'s `--no-recreate` search startup and `m2t_services_ready` to require the live endpoint, health and identity again before tests. A new start replaces the start observation only after verification. No special reinstall, recovery, reset or reindex path.

### 5. Hand off only what was authorized

Update the packaged skill, `--help` and `docs/wiki/{Comandos,Agentes,Codigos-de-saida}.md`. Collect IDs during execution and pass the original root plus actions after confirmed delivery. Use `--worktree` from elsewhere. The worker previews, then confirms only authorized eligible selectors; carry preview refusals into the result. Record the worker exit and each outcome in the workflow's existing closeout. Missing output or worker loss stays unresolved. Retry the original selection after diagnosis; never substitute the checkout's latest run. A callback can arrive after the next task starts. No workflow code or local machine paths belong in the product.

## Risks / Trade-offs

- **Busy checkout or sparse evidence** → leave work pending. An ordinary successful helper usually yields `absent`. Preserve missing receipts, partial captures and unsupported historical runs. Never weaken the guard to increase collection.
- **Out-of-band Docker changes** → scope locks coordinate M2T clients. Recheck identity and use immutable IDs to limit races with other operators. No claim of an atomic check-and-act against arbitrary daemon administrators.
- **Compatibility** → keep new proof private and additive; never synthesize it for an old execution. Existing compatible environments acquire proof through normal verified use. After a downgrade, use a compatible version to resume stopped search if the older endpoint check refuses it. Keep the existing explicit recovery guidance.

## Validation and evidence matrix

Planning baseline: `AGENTS.md`, `openspec/config.yaml`, `tests/run.sh` and `.github/workflows/runner-image.yml` at the context SHA. Apply must compare current policy and installed `develop` references with the planning handoff. No global default, runner recipe, Magento configuration or CI change is planned. Existing Bats tests use a stub Docker client; `tests/live/environment-lifecycle.py` demonstrates isolation, while `magento-continuation.py` starts services manually. Keep those tests and their fixture restrictions. Extend existing fixtures and add one focused live driver for the missing public journeys.

| ID | Boundary and implementation | Proving selection and required observations | Evidence |
| --- | --- | --- | --- |
| T1 | `cli.sh`, `lifecycle_gc.py`, `cmd_exec.sh`, execution metadata | Extend `tests/cli/{gc,exec,environment-lifecycle}.bats` for arguments, current/explicit root, no state/scratch creation, output, lock and receipt safety. New `python3 -B tests/live/selected-cleanup.py helpers` uses Docker for real inactive residue, unchanged preview, physical removal, repeat and ordinary auto-removal. | Pending Apply |
| T2 | Existing locks, admission invalidation, `search_service.py`, runner and ownership checks | Same live `helpers` run: real overlapping command and replacement. Reuse T3 for a completed newer admission. Extend `tests/cli/{environment-lock,integration-operation,groups}.bats` and `tests/installer/{search_ownership,search_service}_test.py` for failed/batch admission, stale run, corrupt evidence, active processes, foreign peer, replaced network/backing, stopped endpoint and history expiry. | Pending Apply |
| T3 | `instance.sh`, `cmd_test.sh`, integration readiness and reuse | `python3 -B tests/live/selected-cleanup.py integration --worktree "$fixture"` with the coordinator's isolated Magento fixture; verify the two public tests and preservation checks below. | Pending coordinated live run |
| T4 | Distributed skill and CLI result handling | Extend `tests/installer/agent_guidance_test.py` and run `python3 -B tests/live/selected-cleanup.py handoff` with the real CLI, asynchronous worker and deterministic single-target failure below. | Pending Apply |

**Preflight.** From the implementation checkout, verify the actual `bin/m2t` target, discovered test paths and selected image builds/digests, Docker Linux amd64 and Compose readiness, PHP/extensions, effective application root, XML, installed vendor and tool versions against the lock where applicable. Check manifest parity and physical tools separately. Verify the checkout mounted read-only at `/code` for Bats. Use unique private state and owned disposable projects; bound subprocesses and barriers. Record setup, candidate, counts, exits and redacted assertions. Only retire proven fixture resources within authorization; preserve failures for diagnosis. Coordinate the supplied Magento fixture's lifetime and cleanup with its owner. Never run broad GC against a shared daemon in a live test.

**T1/T2.** Follow `tests/live/exec.sh` with a minimal disposable Composer project. Run `m2t exec --write -- php -r 'exit(0);'`. For the failure case only, intercept the labeled project helper launch in the test client: perform real Docker create with the original `--rm`, cidfile, image, mounts and labels, simulate failure before start and fail that helper's immediate removal. Require the real public failure summary, Docker-issued full ID and a remaining `created` container. Never fabricate ownership records. Remove injection before preview and collection. Compare state, Docker inventory and neighbors, including an unselected helper and persistent runner. Prove no forced or volume deletion and unchanged result/log. For contention, hold a second real invocation on the same scope at a barrier after preview, confirm preservation and release it. Exercise a same-name replacement with a different CID; keep it intact. Test inspection failure separately from absence.

**T3 and completed reuse.** Use Magento Open Source `2.4.8-p5` (`870a22c63d9d9b68fa3297962e2d5d5841115814`), the repository's `tests/benchmark/EnvironmentTest.php` at `src/dev/tests/integration/testsuite/M2tBenchmark/EnvironmentTest.php`, and effective `TESTS_CLEANUP=disabled`. Reconfirm integration discovery and the identical fixture before running. Paths passed to `test` are relative to the Magento root. Use private distinct report paths:

```sh
m2t --worktree "$fixture" test --junit "$reports/first.xml" dev/tests/integration/testsuite/M2tBenchmark/EnvironmentTest.php
m2t --worktree "$fixture" gc selected --stop-search "$first_run" --dry-run --json
m2t --worktree "$fixture" gc selected --stop-search "$first_run" --yes --json
m2t --worktree "$fixture" gc selected --stop-search "$first_run" --yes --json
m2t --worktree "$fixture" test --junit "$reports/second.xml" dev/tests/integration/testsuite/M2tBenchmark/EnvironmentTest.php
m2t --worktree "$fixture" gc selected --stop-search "$first_run" --yes --json
```

Take `first_run` from the first summary. Require both named tests to pass twice without skips and distinct run IDs. Observe healthy → unchanged → stopped with no process → already stopped → healthy with a new start and the same CID, network, volume identity and nonempty persisted cluster UUID. Verify unchanged database ownership/backing and Magento setup data, vendor revision and mounted cache, preserved first log/report checksums and `m2t runs verify` for both IDs. Check `runner/bin/m2t-integration-phases.sh`'s installation reuse signal and no reinstall. Final stale request must preserve the running service. Use read-only fixture probes for observations only; no manual Docker start/stop, rebuilt selection or mocked Magento.

**T4.** In a test-only workflow driver, prove no dispatch before confirmation or for an empty list. After confirmation launch a separate closeout process using the public preview and apply commands on two T1 residues. Hold the worker at a barrier and require an independent next-task event before releasing it. Fail exactly one confirmed Docker removal; record the actual JSON, exit 78, physical success and outstanding ID via the completion callback. Replay without injection and verify `absent` plus `removed`, exit 0. Preserve the original delivery result. This proves the delegation protocol without claiming discovery by a particular agent runtime.

**Regression gates.** Run focused Bats and installer samples first; include `logs`, `runs`, `unit`, `php-runtime`, `graphql-command`, `e2e`, legacy GC and scoped teardown. If a packaged module is added, update `scripts/distribution.py` and the existing generated installer inputs; verify package/bootstrap parity. Run the complete `tests/run.sh`, installer and benchmark discovery and applicable lint, image smoke and Compose checks from the current workflow. Record required local final-HEAD and hosted results separately. Missing live proof remains pending.
