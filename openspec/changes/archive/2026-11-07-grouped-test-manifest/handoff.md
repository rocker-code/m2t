# Implementation handoff — issue15

> Project names, local paths and test identifiers are anonymized where applicable.

## Scope and approval

Only https://github.com/rocker-code/m2t/issues/15, branch `issue-15-grouped-tests`, retained checkout `/home/beto/Projetos/m2t-worktrees/issue-15-grouped-tests`. Base/producer merge `b682105e13499c194fff724fcee1ffe209afc707`; approved proposal `6c7977d2e6e4c2ae442f5488aece3b7e1afd5fb6`, independent approval [comment6709888453](https://github.com/rocker-code/m2t/issues/15#issuecomment-6709888453), coordinator validation [comment6709899128](https://github.com/rocker-code/m2t/issues/15#issuecomment-6709899128). Fresh Apply verified these before implementation. D1–D9 were preserved, with no material contract deviation.

Implementation and manual requirement→code→test verification are complete: 18/18 tasks. Official active-change strict validation and diff whitespace check passed before archive. Archive/sync belongs in the same feature PR. Exact final head, PR and hosted CI are bound in the subsequent GitHub handoff and private `handoff-final.md`, avoiding a self-referential commit hash here. Independent PR/architecture/CI-preservation and final audits remain required; no merge is authorized.

## Delivered boundaries

Explicit integration-only manifest; independently resolved exact ordered partition; whole-batch ordinary instance lock; isolated children with private unique ID channel; separate private `m2t.batch` v1 ledger and verified artifact copies; truthful selected/submitted/reported/pending/unobserved and partial totals; bounded interruption/liveness; immutable attempts and conservative equivalent-input resume. Existing run v1, live streams, child exits, readiness/snapshot/isolation, cleanup, export and retention remain intact. No automatic pruning/export/retry/parallelism, consumer risk-selection policy or full-suite inference.

## Actual validation

The existing `design.md` matrix contains scenario→code→test results. Final immutable local gates passed: **209 Bats (177 retained +32 additive), 4 benchmark unittests**, Docker ShellCheck, image smoke, PHP lint and no-host-port Compose rendering. Controlled actual PHPUnit10.5.66 proved identical manual/grouped case/dataset identities: 3 cases/2 assertions/1 inherited skip, plus separate failure and filtered-file checks, preserving native streams.

Real isolated integration proof passed: 2 files/cases, 5 assertions; cancellation130; one-time successful-group reuse; new unfinished child ID; immutable prior attempt; completed no-op; verification after own teardown and original-child pruning. Clean dedicated source `/tmp/opencode/issue15-fixture-review`, SHA `ef8cdede65028640094c534202baf8d237681074`, mounted `/src:ro`; final runner `sha256:2a78eaa3c5ccfbbf160e389b628d4c0be79e25806d8734c892bf2bae4875bac9`, PHP8.4.27, source PHPUnit10.5.63, vendor key `c98fd8d10004a210`. Source modes/config/dump hashes unchanged. Own containers/volumes/network removed; clean source, shared caches/images and private evidence retained. Original dirty checkout/DDEV was not modified; no extra real GraphQL matrix or work on the consumer project or issue #1.

Private evidence: `/tmp/opencode/issue15-review-evidence/`, including `local-gates.sh`, `final-real.sh`, native logs/reports/receipts, `overhead.json`, `iteration-history.md` and final input checksum vectors. `final-inputs-before.sha256` equals `final-inputs-after.sha256`; `runtime-inputs-before-real.sha256` equals `runtime-inputs-after-real.sha256`. Prepare-pr verifies committed blobs against these tested bytes.

## Performance and limitations

Comparable warm samples **provisional n=1**, same source/config/workload/toolchain/services/vendor and final runner image: baseline manual154.861s, candidate manual156.436s, batch174.996s (+18.560s). Outside-child16.481s includes all parent work, not just aggregation; identical standalone aggregation replay0.350s including Docker startup; own teardown1.137s. Nested phases are not additive; wall-minus-JUnit is not pure bootstrap. No acceleration, stability, budget or durable performance claim. Legacy `candidate-warm-cart.tsv` lock_wait `0.-451` remains unavailable, not zero or repaired.

Automated OpenSpec implementation verifier **NOT RUN**: installed1.16.1 has no such command; the manual matrix supplies verification. Consolidated workflow metrics unavailable with gh2.46/`--slurp`; no workflow repair attempted. `workflow-status` incorrectly associates prerequisite PR20 with #15: do not treat that heuristic as delivery. Historical failed/invalidated checkpoints are retained, not promoted to final PASS.

## Next gate

Prepare exactly one PR with `Closes #15`, bind final head to tested bytes, and wait for exact-head hosted `runner-image/test` (publish skipped on PR expected). Then hand off to an independent reviewer; atomically release registry ownership to HANDOFF/owner null and retain this checkout. No merge/release/deploy/tag/force-push/worktree removal or primary-main update.
