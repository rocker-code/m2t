# Tasks

## 1. Select exact targets and report independent decisions

- [x] 1.1 Add early `gc selected` dispatch, strict whole-request validation, root binding and ordered text/JSON results in `cli.sh` and the GC coordinator. Extend `tests/cli/gc.bats` for invalid combinations, duplicate and wrong-kind IDs, mixed decisions, exit precedence, redaction and unchanged legacy modes. Verify no fallback to broad GC.
- [x] 1.2 Reuse safe registry reads, existing-file nonblocking locks and under-lock identity checks for each target. Prove T1/T2 with `tests/run.sh tests/cli/gc.bats tests/cli/environment-lifecycle.bats tests/cli/environment-lock.bats`: no preview scratch or provisioning even without state, busy/missing locks, unsafe records, wrong worktree, race after preview and backend failure distinct from absence.
- [x] 1.3 Document selection, consent and results in help and the command and exit-code guides. Verify both forms against CLI examples and the package file list, including bootstrap parity if library files change.

## 2. Remove only attributed disposable helpers

- [x] 2.1 Bind the existing execution ID and private selection/result to the producer classification, helper identity and Docker-issued CID through `cmd_exec.sh` and the execution store. Extend `tests/cli/exec.bats` for normal exit, launch failure, interruption, publication failure and unsupported paths. Verify `logs.bats`, `unit.bats` and `php-runtime.bats` retain summaries, original statuses and persistent generations.
- [x] 2.2 Implement the exact inactive helper check, ordinary ID-only removal and postcondition. Cover changed daemon, ambiguous labels, live/paused helper, missing evidence, replacement and safe repeat in `gc.bats` and `exec.bats`. Verify #36 volume receipts and reference checks are unchanged. Document eligible helpers and limits in `docs/wiki/Comandos.md`.
- [x] 2.3 After the [design preflight](design.md#validation-and-evidence-matrix), implement and run `python3 -B tests/live/selected-cleanup.py helpers` for T1/T2. Capture real Docker creation, injected launch/cleanup failure, normal auto-removal, concurrent use, replacement refusal, unchanged preview, physical removal through the unmodified CLI, repeat and unaffected neighbors.

## 3. Stop and resume dedicated integration search

- [x] 3.1 In the locked integration admission and readiness paths, invalidate old authority before reuse and publish independent restart facts plus the eligible standalone run. Extend `groups.bats`, `integration-operation.bats` and `search_service_test.py` for fresh setup, inherited batch locks, failed admission, completed reuse, missing publication and history expiry. Verify no new authorization from legacy or nonterminal records.
- [x] 3.2 Implement stop eligibility using run integrity, local published operation, runner quietness and exclusive Minimum identity. Check graceful stop and verified repeat in `gc.bats`, `operation-runtime.bats` and `search_ownership_test.py`, including live consumers, altered backing, conflicting peers, superseded runs, timeout and uncertain outcomes. Verify no resource creation in preview or removal on stop.
- [x] 3.3 Resume through existing preparation and readiness, limiting stopped-endpoint handling to independently verified integration backing. Test changed networks and full post-start checks in `search_ownership_test.py` and `search_service_test.py`; run GraphQL and E2E CLI regressions. Document opt-in scope, refusal and automatic restart in `docs/wiki/Comandos.md`.
- [x] 3.4 Implement the `integration --worktree "$fixture"` mode of `tests/live/selected-cleanup.py`. Coordinate T3 execution with the fixture owner on Magento Open Source 2.4.8-p5 as specified in the matrix. Require both public test runs to pass, physical stop, idempotent repeat, automatic restart, matching service/storage, installation and cache reuse, retained evidence and T2 rejection of the old ID. Record real evidence before marking complete.

## 4. Demonstrate asynchronous closeout

- [x] 4.1 Update `skills/m2t-integration-tests/SKILL.md` and `docs/wiki/Agentes.md` with summary-based collection, delivery confirmation, optional stop, subagent dispatch, queue continuation, public preview/confirmation and bounded retry reporting. Extend `tests/installer/agent_guidance_test.py`; verify the shipped skill and absence of manual Docker or checkout instructions.
- [x] 4.2 Implement and run `python3 -B tests/live/selected-cleanup.py handoff` for T4. Prove no early/empty dispatch, a next-task event while the worker is held, actual CLI partial failure and callback record, unchanged delivery outcome and successful same-selection retry.

## 5. Verify the combined change

- [x] 5.1 Reconcile T1–T4 evidence with the candidate and run complete `tests/run.sh`, `python3 -B -m unittest discover -s tests/installer -p '*_test.py'`, benchmark discovery and applicable project checks from the design. Verify `openspec validate add-selective-delivery-cleanup --type change --strict` and review the implementation against all four deltas.

## Workflow follow-up

- After required pre-archive proofs and review, archive and verify the synchronized specs, update the changelog and repeat required local checks on the exact clean final commit. Track hosted results separately under the delivery workflow.
