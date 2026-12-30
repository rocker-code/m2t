# Tasks

## 1. Candidate production and preflight

- [ ] 1.1 Reconcile AGENTS.md, Engineering Principles, installed develop policy (WORKTREES, AI_WORKFLOW, TEST_STRATEGY, CI_PERFORMANCE) and workflow protections with base `6bb95c4b2dbf960c5f43fc610020e407a33bdbb8`. Record differences and verify the pinned fixture, discovery paths, rollback ownership and private executor prerequisites before expensive tests.
- [ ] 1.2 Align `tests/image-variants.sh` with source targets and export the validation catalog and per-variant archives. Prove unique builds, retained smokes, aliases, immutable upstream pins and rejection of swapped, missing, stale or corrupt inputs with focused producer tests. Document the producer and retention limits.

## 2. Native check

- [ ] 2.1 Implement single-cell selection and init with the pinned fixture and candidate CLI. Test all three rows plus mixed paths, checksum, profile, runner and credential failures. Verify actual mount, locked packages and executables, PHP, Composer, PHPUnit, image IDs and service readiness at their effective setup stages before running native cases.
- [ ] 2.2 Reuse `tests/live/native-suites.py` selections and enforce the design's JUnit and process invariants. Cover each PHPUnit generation, incorrect totals or datasets, stale or skipped evidence and nonzero exit with passing XML. Document and run one local cell through the same entry point.
- [ ] 2.3 Isolate and bound execution and teardown. Exercise assertion failure, timeout, interrupted cleanup, peer survival, unchanged checkouts and synthetic secret redaction. Verify only expected services start and the seeded store is searchable.

## 3. Workflow, gate and reporting

- [ ] 3.1 Wire trusted events, manual reproduction, nine named jobs and always-run gate into `runner-image.yml`. Extend `tests/installer/workflow_auth_test.py` and `image_publication_test.py` for fork refusal, exact checkout, least privilege, fail-fast disabled, protected dependencies through promotion, retries and independent consumer proof. Document required settings, names and reviewed fork procedure.
- [ ] 3.2 Emit v1 records and reconcile authoritative attempts. Add focused reader tests for partial retry, cancellation, changed build, duplicate, missing, expired, malformed, replayed and malicious evidence. Verify strict safe fields, bounded summaries and unavailable states. Document #123 retrieval, retention, examples and rerun commands.

## 4. Integration

- [ ] 4.1 Run focused samples below before broad CLI, installer and workflow regression checks. Record exact revisions, outcomes, measured costs, evidence references, unverified assumptions and remaining risks in the delivery handoff. Preserve all existing required proofs.

## Validation

All implementation and hosted evidence pending. Recheck invalidated proofs after changes.

| Acceptance | Implementation and assumption | Proving sample |
| --- | --- | --- |
| C1 P01/P02/P07/P08 | image-variants, source labels, selected pinned store and native cases | Verify one cold row locally, then nine real Actions jobs with SHA, runtime, counts, service scope, transfer and phase measurements |
| C2 P03/P09 | failure propagation and job retry | Hosted controlled assertion failure, peers finish, blocked gate, rerun failed job with fresh evidence and verify recovery |
| C3 P03/P05 | native JUnit verifier and cleanup | Negative XML/process corpus, original exit and bounded redacted summary |
| C4 P04/P06/P10 | checkout and credential policy | Workflow auth tests, simulated fork and absent auth, private HOME and clean Git state |
| C5 P07/P11 | config, lock and image verification | Give m247 an m248 root or wrong runner; reject before invocation |
| C6 P03/P09/P10 | attempt reconciliation and v1 reader | Cancelled latest job, cross-SHA replay, gate-only retry and missing artifact cannot recover invalid proof |
| C7 P03/P12 | release policy and existing installer | Publication and distribution tests distinguish ordinary m249 PHP 8.5 from installed PHP 8.4; no live release |

## Workflow follow-up

- After native verification, archive, changelog and mandatory clean final-HEAD local proof, obtain independent review and authorized hosted verification. Require C1 and C2 Actions evidence before delivery; record exact run, job and attempt links and confirm all nine successful checks on the final SHA. Verify main after merge separately.
- Record the effective contract, read permissions and safe examples on #122 before #123 integration. Keep release and settings changes outside this delivery.
