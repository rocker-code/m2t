# Design

> Project names, local paths and test identifiers are anonymized where applicable.

## Context

See `proposal.md` for motivation and scope. Discovery baseline is remote `main` / this reserved checkout at `b682105e13499c194fff724fcee1ffe209afc707` (PR #20 tree matches reviewed `9ea13758639c9450f40a8ea2f6ae7a9e337f16d8`). Primary local main remains untouched at `238ec220`; original dirty checkout/DDEV is not an input to planning. No prior #15 remote branch, PR or OpenSpec change was found; unrelated active changes are left alone.

Inspected current implementation:

- `scripts/lib/cmd_test.sh` validates host arguments, starts a v1 run before preparation, then image/vendor, instance lock, services, sync, report invalidation and runner invocation. It requests JUnit/timings even without explicit destinations; explicit report behavior remains separate.
- `runner/bin/m2t-lib.sh` resolves paths/globs in sorted order and selects `phpunit-rancho.xml.dist` before `phpunit.xml.dist`. Path arguments can currently include directories and arbitrary PHPUnit options. Group mode deliberately offers a smaller explicit file grammar; simple mode retains the current grammar.
- `runner/bin/m2t-run` owns a setsid session and `run.tuple` (run ID, session/start identity), clears stale reports and streams PHPUnit. `run_registry.sh` copies reports only across a stable matching tuple, verifies before/snapshot/after fingerprints and uses bounded tee drain with KILL of the owned forwarder when needed.
- `cmd_runs.sh` supplies a bounded strict Bash JSON parser (8 MiB, depth 32), offline metadata-first integrity verification and private portable export. v1 intentionally accepts only three artifact entries and seven states. It is not a batch store or resume authorization API.
- `tests/cli/{progress,run-registry,runs,timings,lock,readiness,graphql-command}.bats`, `tests/runner/{args,run-registry,live-progress,snapshot}.bats` and `tests/fixtures/phpunit10` are the reuse points. Controlled PHP tests can prove orchestration/JUnit without Magento; they cannot prove real source-to-runner selection receipt and lock lifecycle alone.
- Trusted `.github/workflows/runner-image.yml` requires ShellCheck, benchmark unittest, full Bats, image smoke, benchmark PHP syntax and no-host-port Compose rendering. Hosted benchmark and GraphQL consumer examples are manual, not automatically required performance experiments.

All seven current live specs were read, including #11 progress, #12 registry and #13/#14 sandbox/readiness/snapshot constraints. `my-ai-skills#33` and all its comments were read as consumer-procedure evidence only; no installed-workflow update or external implementation is needed.

## Goals / Non-Goals

**Goals:** mechanically prove the chosen file partition, distinguish submission from observed test outcomes, retain evidence and resume safely. Keep the existing runner/registry the authority for individual execution rather than parsing progress strings as success proof.

**Non-goals:** no risk-based selection algorithm, full-suite declaration from a subset, grouped GraphQL, new daemon/database/host interpreter, automatic resume, new parallelism, retry policy, fixture sharing, service or suite shortcuts, CI changes, or speed guarantee. A batch does not establish that independently authored test groups are order-independent; the consumer owns fixtures/rollback and full-suite policy.

## Decisions

### D1. Manifest interface and ownership

Extend `m2t test` with `--manifest <file>` and optional `--resume <batch-id>`. `--no-wait` and existing safe `--tag` correlation may accompany it. Reject positional paths, `--config`, `--junit`, `--timings`, arbitrary PHPUnit CLI arguments and `--resume` without a manifest in group mode (64). The manifest owns config/filters; canonical reports are in the announced private batch directory. Existing simple calls are not re-parsed through the new grammar.

Manifest v1 example (project-authored, not a new default selection):

```json
{
  "schema": "m2t.test-manifest",
  "schema_version": 1,
  "selection": ["app/code/Example/Module/Test/Integration/*Test.php"],
  "config": "phpunit-rancho.xml.dist",
  "phpunit": {"filter": "testExample", "group": [], "exclude_group": []},
  "groups": [
    {"id": "first", "files": ["app/code/Example/Module/Test/Integration/FirstTest.php"]},
    {"id": "second", "files": ["app/code/Example/Module/Test/Integration/SecondTest.php"]}
  ]
}
```

Required: schema/version/selection/groups. `config` optional (resolve existing runner precedence and freeze concrete relative config). `phpunit` optional, defaults to empty filter and empty group/exclude lists. Group IDs match `[a-z][a-z0-9-]{0,63}` and are unique. `filter` is a nonempty string when supplied; group names are nonempty strings and repeated option values preserve array order. Only `--filter`, `--group`, `--exclude-group` are generated, as distinct argv values, never shell text. No per-group overrides: one selection context makes comparison/resume unambiguous. Reject all unknown/duplicate keys, wrong types, null option values, control characters and empty selections/groups (64). Bound JSON to the existing parser's 8 MiB/depth 32; reject unreasonable expansion if its canonical document exceeds that bound instead of silently truncating.

Reuse the strict Bash reader and safe JSON encoder for host validation; no jq/PHP prerequisite on the host. Filters may contain regex punctuation, but no NUL/newline; persist their digest rather than raw arbitrary strings in summary metadata. The original manifest is private sensitive input, not an exported run argument dump.

Rejected: six shell commands (untraceable), YAML/eval (new parser/security dependency), arbitrary options (config/report/discovery overrides defeat coverage), per-group filters (overlapping test identities and unclear equivalence), a new `test-groups` top-level execution path (duplicates common preparation).

### D2. Resolve independent intended set and exact group partition

Paths are relative to `src/`, use existing shell glob matching/sort semantics and MUST resolve to regular `.php` files; directories, absolute paths, `..` components, runtime-catalog paths, control characters, symlink files/directories and empty matches are rejected. Supporting explicit file/glob manifests does not remove existing directory support in simple calls. Canonical normalized relative paths use `/`, bytewise `LC_ALL=C` sort; literal whitespace is preserved through arrays/NUL framing. Never let shell expansion execute project text. The config path is relative to `src/dev/tests/integration/`, a regular non-symlink file inside that directory, with the same no-traversal rule.

Resolve `selection` independently from every `groups[].files` list. Report duplicates even within a list/overlapping patterns rather than silently deduplicate. Compare sets: omitted = selected minus grouped; extra = grouped minus selected; duplicate = any file with assignment count > 1. Any discrepancy fails 64 before the first child or services. Record original pattern digests, concrete selected files, group membership, config path/hash and filter digest in canonical `selection.json`; hash it. Do not derive intended selection from group union, CI shards or project risk assumptions.

Immediately before each group and after its child completes, compare the stable input identity and resolved partition again. An edit or changed glob membership stops the batch; pending groups remain explicit. Stable-source/transient-reverted-edit limitation from #12 remains documented: use an immutable dedicated checkout for definitive evidence.

### D3. Separate batch store, query and immutable attempts

Store under `${XDG_STATE_HOME:-$HOME/.local/state}/m2t/batches/<batch-id>/`, never `m2t/runs`. ID: `batch-YYYYMMDDTHHMMSSZ-<8 random hex>`, exclusive mkdir retries like run IDs. Use 0700 dirs/0600 files, lifetime/update locks, private temporary files and atomic rename. Refuse symlink ancestors and unsafe destinations. Fail before starting a child if batch publication is unavailable (69); do not change simple-run fail-open telemetry.

Layout: `batch.json`, `selection.json`, `SHA256SUMS`, private manifest input, and `attempts/<ordinal>/groups/<group-id>/` containing selected child evidence (`run.json`, `output.log`, `junit.xml`, `timings.tsv`, child `SHA256SUMS`) plus the runner receipt. Old attempt files are never rewritten. Resume appends an attempt and atomically updates the batch's selected references; only one successful verified attempt contributes per group. Never sum all attempts or nested suite containers. Hash every contributing artifact and metadata document. This is integrity, not authenticity.

`m2t batches show <id> [--json]` reads/reconciles the batch without requiring its source directory or a running instance for terminal evidence. Unknown/unsafe IDs exit 64; integrity failure exits 1. Human output shows selected/submitted/reported/pending files, per-group result/child ID, totals, partial flag and verification time/source. JSON contract:

- `schema: "m2t.batch"`, `schema_version: 1`, `batch_id`, `kind: "integration"`, `state`, `terminal`, nullable integer `exit_code`, UTC RFC3339 millisecond `times`, `verification {verified_at, source, reason}`.
- Batch `state`: `preparing|running|passed|failed|interrupted|incomplete`. These are batch-specific; provisional abrupt loss has `terminal:false`, unknown exit/finish. A witnessed incomplete finalization has `terminal:true`, exit69 unless child failure wins. No new state enters `m2t.run`.
- `selection {digest, config_digest, filter_digest, selected_files}`, `identity {code, configuration, environment, available, reason}`; code reuses v1 identity rather than redefining it.
- `groups[] {id, files, state, child_run_id, child_state, child_exit_code, attempt, reused, reason, counts, evidence}`. Group states `not_started|running|passed|failed|interrupted|incomplete`; nullable child fields before launch. Evidence references are safe batch-relative paths with hashes, not arbitrary file paths.
- `coverage {selected, submitted, reported, not_started, not_observed, unexpected, complete}` contains concrete path arrays; `totals {tests, assertions, failures, errors, skipped, partial}` sums known reports; each unavailable group `counts` is null. Also `missing_reports[]`, `attempts[]` and `sensitive_artifacts[]`. Known subset totals may be zero but are explicitly partial; never encode an unknown group as a zero-count success.

Raw private manifests/filters, logs and JUnit are sensitive. Metadata uses #12's safe environment allowlist, credential-free remote and runtime exclusions. Do not add raw filters, arbitrary env values or auth paths to v1 or portable metadata. No new automatic batch export is included; document reviewing private files before sharing. Existing `runs export` still excludes logs/JUnit by default.

Batch evidence is self-contained so explicit child-run pruning cannot invalidate it. No automatic batch retention/pruning change is included; `down/reset/gc` leave this namespace alone. Document explicit operator removal of an inactive exact batch directory as a separate data-retention action, never as part of instance cleanup. Tests use a temporary XDG state root and remove only their owned resources.

### D4. Reuse the single-run path under a batch-wide lock

Keep the outer batch lifetime lock and integration instance lock through the whole ordered batch, including report capture and gaps. An internal orchestration helper factors the existing single-run execution into a child subshell with isolated registry globals/traps, preserving the original simple-call wrapper. The child receives the already-held lock descriptor through an internal function contract, not a public flag/environment variable that skips locking. Validate its identity; do not recursively reacquire the same flock and deadlock. Other test/down/reset/gc calls see the ordinary busy lock. `--no-wait` retains exit73. Image/vendor setup can use current cache semantics; no phase-skipping optimization is authorized.

Child IDs must be reported through a dedicated private control channel after successful registry creation, not inferred from the newest run, arbitrary stdout/log lines, or tags. The wrapper records the exact child ID and original exit, streams original stdout/stderr without buffering and finalizes the child before the parent evaluates it. A missing child ID is incomplete evidence, never fallback to an old record. Existing tags remain workflow_run/issue/stage only; do not encode batch/group IDs by extending their key contract.

Each child gets its own temporary/scratch directory and EXIT cleanup context; child cleanup must not remove the parent's manifest, control channel or batch lock. Close private control/update descriptors in unrelated descendants and forwarding processes so an inherited pipe cannot keep the supervisor waiting indefinitely. Explicitly test this ownership boundary alongside the existing bounded-drain regression; never rely on subshell variable isolation alone to isolate filesystem cleanup or open descriptors.

Fail-fast after any nonzero child, mismatched identity or incomplete evidence. A test failure does not silently run later groups and a resume is explicit, not an automatic retry. Parent output/summary goes to stderr; native PHPUnit stdout for each child stays intact. Do not run `down`, reset databases, bypass Magento isolation annotations or alter cleanup flags between groups. Consumer-required final teardown remains outside batch execution and under existing locks.

### D5. Attribute selection and report evidence, not progress strings

Add an internal runner selection receipt, only requested for group mode, immediately before PHPUnit after its argv/config resolution. It records schema/version, exact run tuple, resolved config/hash, concrete submitted src-relative files and effective filter digest. Parent captures it across the same stable run tuple while holding the instance lock; copy it before the next child clears output. A missing receipt, old image without support, changed tuple, extra/missing submitted file or wrong config is incomplete evidence. Simple runs do not require the receipt or change their exit semantics. It is parent-owned evidence, NOT a fourth v1 artifact.

Parent copies completed child artifacts under the held lock and validates the final v1 record/checksums (including private/public-record consistency where existing export helpers require it). Internal copy must retain private path/identity data needed for equivalence without calling a sanitizing portable export and then expecting worktree fields to remain. Public child schema/export remains unchanged. A subsequent gc cannot destroy these private copies. Explicitly handle record-unavailable and partial-output flags; no successful group is accepted from exit code alone.

Use a small PHP helper in the existing runner image for JUnit parsing and aggregation; no host PHP. Disable external entity/network resolution; reject DTDs, malformed XML, negative/missing/nonintegral counters and unsafe paths. Sum leaf suites exactly as #12 does; validate tests/assertions/failures/errors/skipped. Preserve original cases, data-set names, failures/errors/skips and diagnostic content in aggregate JUnit; never invent testcases for pending groups. Write a `testsuites` container around verified child suites; aggregate counts sum those child totals exactly once. Missing reports are described in ledger/human summary, and aggregate JUnit is labelled partial there. Copy the aggregate to host before releasing the instance lock; it then survives teardown.

Report file identity comes from JUnit testcase/leaf-suite file attributes, normalized from `/app/src/` or equivalent validated src paths, not guessed from class names or progress. `reported` means at least one case (including a skip) is reported for that selected file; it is not execution of every method in the file. Unknown/missing file metadata => `not_observed`, missing/malformed reports => incomplete, outside-selection test file => `unexpected` and incomplete. Inherited tests retain their concrete suite file attribution where PHPUnit supplies it; add a controlled inherited-skip fixture to verify this. If a supported PHPUnit format cannot attribute a file, do not guess: expose unknown coverage and fail the aggregate's completeness gate. This limitation is documented, not a reason to rewrite consumer PHPUnit XML.

Filters are preserved exactly but may intentionally leave selected files unobserved; group mode then returns incomplete rather than pretending they ran. The project can explicitly choose the corresponding file subset in both independent selection and groups. Skip-only reports are visible and may complete *file accounting* with exit0, but never prove executable tests or any consumer-required minimum; simple GraphQL's existing skip-only/empty guard remains unchanged.

### D6. Exit, status and interruption precedence

Validation64, worktree65, busy73 and prerequisite statuses retain existing meanings. Once a child fails, its first observed nonzero exit is the aggregate exit. Otherwise controlled cancellation130 wins over reporting loss; evidence incompleteness69 wins over success. Resume precondition mismatch/unavailability78 starts no child and does not alter the previous attempt. All child exits, group/report reasons and partial counts remain separate fields. An exit0 child with JUnit failures/errors is evidence-inconsistent, batch failed69; never mutate the child to make it agree.

`passed/0` requires all selected groups complete, valid nonpartial child artifacts and receipt, stable inputs, all selected files reported and no failures/errors; skips remain explicit. A successful subset never proves a consumer's entire required suite. Incomplete test methods, risky outcomes or stop-related omissions must not be inferred as successful assertion coverage from totals: preserve native PHPUnit's outcome/exit policy and the original reports.

Parent cancellation forwards to the actual child; child executes existing m2t-stop, registry finalize and stage cleanup. Preserve bounded finalization and the ignored-TERM/inherited-pipe regression delivered in #12; do not add an unbounded `wait`, broad PID kill or cleanup swallowing the original exit. Parent finalization must itself be bounded. Controlled parent cancellation during gaps marks unstarted work without launching another child.

After SIGKILL, query checks the original host PID/start ticks and lifetime lock, then reconciles the exact child through delivered registry machinery. Containers, stale lock files, mtime or JUnit alone never prove activity/success. If runner is alive/detached, refuse resume as busy73; if unverified refuse78 and direct the operator to existing scoped stop/status/reset recovery. Only a positively established gone session with free instance lock permits a new child attempt. Do not promote a SIGKILL-interrupted child to passed even if JUnit exists.

### D7. Conservative resume equivalence

Under the batch lock and instance lock, before starting another child:

1. Verify prior ledger/selection/artifact hashes, selected successful child final records, no partial flags and no active/unverified runner. A new attempt points to verified prior successful groups once; failed/interrupted/incomplete groups are re-executed with new IDs. A prior complete successful batch is a no-op verification returning0, not another execution.
2. Resolve the current manifest again. Require the canonical entire manifest meaning/order, full partition, resolved config name/content hash and option digests equal. No per-group invalidation optimization: any input mismatch rejects reuse for the entire batch (78), with a new non-resume batch as the recovery. This conservative choice avoids assuming dependency locality.
3. Reuse #12 code capture with its scope exclusions and before/snapshot/after comparisons. Require clean or reproducibly dirty stable fingerprints, never ambiguous/unavailable, same worktree and HEAD/fingerprint. Config bytes are hashed explicitly even if Git ignores them; an ignored copied input still makes #12 code identity unavailable. Manifest outside the worktree is independently hashed; batch outputs live outside code so they do not contaminate its identity.
4. Capture effective environment from known sources: immutable runner image ID and runner payload/toolchain identity, CLI implementation digest, Composer/vendor key, resolved immutable DB/search/cache/AMQP image IDs and effective allowlisted memory/OPcache/startup/service resource settings, plus delivered Compose/snapshot policy digests. Use defaults, not only raw env strings. Container IDs, timestamps and host paths are not equivalence identities. Do not hash/read excluded host runtime secrets or arbitrary environment values. Same immutable runner image pins PHP/Composer; composer.lock/vendor key pins PHPUnit. Unknown image/toolchain identity blocks resume; do not trust a mutable tag alone.
5. Resolve environment IDs without creating/reusing a partial installation as proof. A teardown/recreated instance can resume with the same effective immutable identities; services/preparation still follow existing readiness/cleanup. Reused prior **evidence** is not a claim to reuse mutable database state. Recheck identities before/after each new child. No override for mismatches.

No fingerprint promises detection of transient source edits reverted between captures; document stable-source requirement. Arbitrary externally mutated sandbox contents are not an equivalent test environment; normal m2t preparation/isolated test rollback remains mandatory.

### D8. Producer contract final freeze and dependency map

Mode: final-freeze verification of same-repository #12 producer, not planned capability; consumer is #15. All current public code, v1 requirements and producer Bats assertions were inspected at immutable merge `b682105`. Delivery evidence was refreshed: [final independent audit](https://github.com/rocker-code/m2t/pull/20#issuecomment-6709621921), [merge/tree verification](https://github.com/rocker-code/m2t/pull/20#issuecomment-6709636373), [kaizen NO PROCESS CHANGE additional](https://github.com/rocker-code/m2t/issues/12#issuecomment-6709644127). Producer execution evidence is read, not rerun in this planning session.

| #15 scenario | Delivered producer operation/fields | Enforcement / failure | Consumer use or addition |
|---|---|---|---|
| AC5/T1 completed evidence | `test`, `runs show` v1 ID/state/exit/counts/artifacts | `run_begin`, final record, stable tuple collection; telemetry may warn/fail open | Exact child ID channel, private verified copies and batch ledger are new #15 work |
| AC4/T3 unchanged vs edited code | `runs fingerprint --run`, code.identity/fingerprint/after_snapshot | scoped Git reads before/snapshot/after; ignored copied input unavailable | Reuse fingerprint; new config/effective-env equivalence is #15, NOT already delivered |
| T3 detached/stale process | `runs show` verification/source/runner, provisional incomplete | PID/start + lock; matching runner tuple/session; bounded probes | Do not treat `terminal:false` as success; prove runner gone before retry |
| AC3/T5 missing or tampered JUnit | `runs verify <id|dir>`, artifact status/hash, nullable counts | metadata-first checksums, strict parser; 1 mismatch,64 unknown ID | Aggregate only complete eligible evidence; XML/file-accounting helper is new |
| AC5/6 retention and privacy | private host state, explicit run pruning, export defaults | terminal-only gc; local paths sanitized in portable exports; logs/reports opt-in | Own batch namespace/copies; no extension of child retention/export |

Public v1 fields/enums/nullability, IDs, timestamps, auth (local owning Unix user, no network authorization), safe tag keys and query errors remain as delivered. No new external API/schema dependency is needed. #12 and #11 are hard delivered prerequisites; #33 is read-only selection-procedure context, not a missing producer. **CONTRACT FROZEN — #12 at `b682105e13499c194fff724fcee1ffe209afc707` for the delivered child contract above.** Recheck against the actual Apply base; any producer contract change invalidates this freeze. Batch/receipt/config/environment promises remain proposed until #15 is implemented and tested.

### D9. Audit, exploration and ready gate

Issue audit result: **READY FOR EXPLORE**. Problem still exists: current code runs one invocation, has no independent manifest partition, parent ledger, aggregate or resume. Reported 676 cases/24 ACL skips/88 minutes belong to historical consumer evidence in the issue, not a measured m2t baseline. No prior #15 branch/change/PR was found. Full live issue15 comments and issue19 were refreshed; issue19's old #11/#12 snapshot is superseded by verified delivery above.

Official installed `openspec-explore` skill and `.opencode/commands/opsx-explore.md` were used as the exploration workflow; actual CLI supports list/show/context/new/status/instructions/validate, not a shell executable named `/opsx-explore`. Do not invent a shell slash invocation or claim it executed. First exploration traced current code/spec/tests; second refreshed issue/comments, immutable producer and resolved D1–D8 before release of this proposal. Official `openspec-propose` skill drives scaffold/artifact instructions in dependency order. No Apply or runtime experiment occurred.

Ready checklist: objective, expected behavior, scope/non-goals, native reuse, contracts/state/errors, edge cases/compatibility, dependencies, observable criteria and tests are addressed in D1–D8 and matrix below. Auth is existing local-user ownership; no business authorization change. Decisions are routine interface/safety choices delegated by #15's Explore instruction and consistent with current isolation/report patterns, not new owner policy. No material unresolved question. **READY FOR PROPOSAL**. Independent planning review remains pending; this document is not PLAN_VALIDATED.

CI-performance diagnosis: **DIAGNOSED (mechanism); measured batch overhead unavailable**. Current selection is one runner invocation with repeatable image/vendor/services/sync work; registry telemetry and runner_wall/JUnit timings exist. Historical consumer timings are not comparable measurements. Only experiment is equal-input simple/manual sequence versus automated same-group batch; no speedup hypothesis or hosted-run quota. Full gates stay unchanged. `workflow-status` currently heuristically associates merged PR20 with #15 because it mentions the dependency; that output is not #15 delivery. Consolidated workflow metrics remain unavailable with installed old gh/`--slurp`; no workflow edits are authorized to fix that.

## Acceptance, preservation and test matrix

IDs are the issue's AC1–6 (body order) / T1–5. This is the original planning matrix updated with actual implementation/proving evidence. `batch_manifest.sh` / `cmd_batch.sh` below live in `skills/m2t-integration-tests/scripts/lib/`. No consumer suite or CI obligation was narrowed.

| Scenario / concrete risk | Requirement | Layer and proving check | Existing obligation → retained/new proof |
|---|---|---|---|
| Valid two-group manifest, filters/config and resolved exact partition | AC1,AC2,AC6/T1,T4; D1–2 | `batch_manifest.sh:m2t_batch_manifest/expand`; `cmd_test.sh:m2t_test_single`; CLI groups + unchanged runner args tests | PASS: exact independent partition, literal spaces/NUL framing, option order; real batch2 cases/5 assertions matches manual identities |
| Missing/omitted/extra/overlap files, directory/traversal/symlink, malformed/duplicate JSON keys or unknown fields | AC2,AC6/T4; D1–2 | CLI groups table cases; `m2t_batch_path` validates appended components and src/config-root ancestors | PASS:64 before children; literal existing shell-substitution filename remains data; no eval or outside config capture |
| Real pass/fail/skip/inherited skip, filters, nested JUnit and same selected totals as simple execution | AC1,AC3,AC6/T1,T2,T5; D5–6 | `runner/bin/m2t-batch-report.php`; `tests/live/grouped-phpunit.sh`, runner groups | PASS actual PHPUnit10.5.66: manual and grouped3 cases/2 assertions/1 inherited skip, exact dataset/case IDs; separate failure1 and filtered-file report, native stdout/live stderr retained |
| Exit1 then pending group; missing/malformed/stale JUnit; receipt tuple mismatch; exit0 with unavailable registry | AC2,AC3/T2,T5; D4–6 | `cmd_batch.sh:m2t_batch_capture/m2t_cmd_batch`; CLI groups capture, missing-report, unavailable-publication and partial-evidence tests; PHP parser cases | PASS: first1/76 preserved, later groups pending, unknown counts null, zero child plus missing/inconsistent evidence69, snapshot identity required; existing no-stale-export tests unchanged |
| Interrupt during child and between children, bounded finalization, current child identity | AC2,AC3,AC5/T3; D6 | CLI controlled cancellation/watchdog + inter-group identity-check regression; native source interrupt/resume | PASS:130, first group retained, second interrupted; receipt still proves submitted files while missing report is not-observed. No launch after gap cancellation; no broad kill; original drain regression unchanged |
| SIGKILL, detached runner, original PID reused, unknown Docker/liveness | AC3,AC4/T3; D6–7 | `m2t_batch_observe/runner_gone`; actual owned-parent SIGKILL/child-lock test, provider alive/gone/unverified cases; existing runs PID/tuple tests | PASS: lifetime lock released without releasing child's instance lock; busy73/unverified78; late terminal child stays incomplete at parent level, never promoted from JUnit |
| Resume same stable inputs once, changed code/config/filter/manifest/env/image, missing/tampered retained evidence | AC4/T3; D7 | `m2t_batch_identity/verify_retained`; temp-Git CLI cases and native resume | PASS: clean/stable-dirty identities, config/filter/resource/image/CLI-entry-point mutations, malformed toolchain unavailable, tamper78; chosen groups counted once, persisted reused flag survives query, completed no-op leaves checksums unchanged |
| Instance lock held across gaps, --no-wait busy, down/reset/gc other instances unaffected | AC6/T2,T3; D4 | `cmd_test.sh` internal descriptor handoff; CLI contention + existing lock/scope tests; native two-group runs | PASS: ordinary instance lock held by parent across preparation/copy/gaps, private regular-file ID channel unique per attempt; no recursive lock acquisition or shared scratch cleanup |
| Teardown and explicit child pruning leave private batch evidence readable and verifiable | AC5,AC6/T1,T3; D3 | `m2t_batch_capture/verify`; native `final-real.sh` down + scoped run-prune + offline query | PASS: both final batch and resumed batch verify after own containers/volumes/network removal and original child records pruned; immutable attempt hashes unchanged |
| Unobserved file after filter, skip-only file, JUnit unknown file attribution | AC2,AC3,AC6/T4,T5; D5 | Runner PHP parser + actual PHPUnit fixture; CLI filtered-out-file coverage arrays; owner-based pending classification | PASS: selected/submitted/reported remain separate; attempted unknown/unreported files not-observed, only unstarted groups pending; skips explicit, no guessed class attribution or passing assertions |
| Sensitive manifest/filters/auth, private modes, unsafe artifact entries | AC5,AC6/T4; D3,D5 | `m2t_batch_safe_destination/verify`; CLI sentinel,0700/0600, symlink, unsafe checksum, private/public consistency and auth000 tests | PASS: strict bounded JSON/XML, DTD/external resolution rejected, no excluded runtime secret read or automatic export; private child identity retained, v1 export defaults unchanged |
| Existing simple integration, GraphQL empty64/hygiene69/earlier1, progress fail-open, AMQP recovery/unreadable source | AC3,AC6; preservation D4,D6 | Final no-argument `tests/run.sh`, image smoke, unchanged trusted workflow gates | PASS:209 Bats (177 baseline retained +32 additive),4 benchmark unittests, Docker ShellCheck, image smoke, PHP lint, no-host-port Compose. Before/after runtime input checksums match; no consumer XML/test or CI change |
| Overhead of grouping, not savings | AC1,AC6/T1; D9 | Same final immutable image/source/config/files/filter/vendor/services, serialized warm baseline/manual/batch sample; `overhead.json` | PROVISIONAL n=1: baseline154.861s, candidate manual156.436s, batch174.996s (+18.560s); outside-child16.481s includes all supervision/identity/copy/aggregate. Identical aggregate helper replay0.350s, own teardown1.137s. One malformed legacy lock_wait value is unavailable, not zero or repaired. No acceleration/budget claim |

### Implementation verification evidence

Automated official implementation verifier: **NOT RUN** — installed OpenSpec1.16.1 exposes no such command (`openspec-help.txt`). The requirement/scenario→code→test matrix above is the manual verification, not a claim that strict schema validation verifies implementation.

Private evidence root: `/tmp/opencode/issue15-review-evidence/`. `final-inputs-before.sha256` equals `final-inputs-after.sha256`; `runtime-inputs-before-real.sha256` equals `runtime-inputs-after-real.sha256`. Final implementation commit binding is recorded by prepare-pr without changing tested runtime bytes. Exact-head hosted CI remains a separate subsequent gate.

Native source: clean dedicated `/tmp/opencode/issue15-fixture-review`, HEAD `ef8cdede65028640094c534202baf8d237681074`, read-only `/src` mount, selected file modes and dump/config hashes unchanged. Final runner `sha256:2a78eaa3c5ccfbbf160e389b628d4c0be79e25806d8734c892bf2bae4875bac9`, PHP8.4.27, controlled PHPUnit10.5.66 (source workload10.5.63), vendor key `c98fd8d10004a210`, Docker29.9.3. Final batch `batch-20261107T191133Z-4577e7c6`; interrupted/resumed batch `batch-20261107T191429Z-237086d5`: both passed2 cases/5 assertions after resume, then verified after own teardown/pruning. Original dirty checkout/DDEV was not modified; no new real GraphQL matrix was run. Shared images/vendor caches and clean source/evidence are retained.

Historical failures/invalidated checkpoints are classified in `iteration-history.md`; they are not final PASS evidence. Timing is provisional, nested phases are not double-counted, wall-minus-JUnit is not pure bootstrap, and the aggregation replay is a standalone helper measurement rather than isolated in-parent timing.

### Commands and prerequisites used by fresh Apply

- Focused feedback: `tests/run.sh tests/cli/groups.bats tests/runner/groups.bats tests/runner/args.bats tests/cli/lock.bats tests/cli/progress.bats tests/cli/run-registry.bats tests/cli/runs.bats tests/cli/timings.bats tests/cli/graphql-command.bats`. This invokes Docker-built test/runner images; host PHP/Composer/Bats/ShellCheck are not assumed. New files should join current default directory discovery automatically.
- Actual controlled PHPUnit fixture: use `tests/fixtures/phpunit10` installed with Composer **inside the candidate runner image** and new batch report tests, preserving the current autoload/progress setup. Record exact PHP/PHPUnit/lock/image and cases/assertions. Parsing units do not substitute for actual PHPUnit XML/progress generation.
- Real boundary proof is limited to changed integration selection receipt, supervisor/child lock handoff, host persistence and resume equivalence: two representative existing integration files from a dedicated clean immutable Magento test checkout, same grouping/filters as equivalent manual simple calls, then own teardown and verify batch evidence. Existing `tests/live/{live-progress,run-registry}.sh` provide patterns, but do not execute their hardcoded issue12 sandbox verbatim for #15. Add/use a uniquely named issue15 sandbox/source and verify actual read-only mount, clean source hash/modes and owned Docker resources. Do not create new Magento fixtures or run a large suite to prove JSON arithmetic.
- Authorized local test dump purpose remains as confirmed in [issue11 comment6701519330](https://github.com/rocker-code/m2t/issues/11#issuecomment-6701519330); do not ask again for the same authorized input/purpose. It is consent, not proof of sanitization or permission to publish data. Reuse only the dedicated clean source/test input; never touch dirty original checkout/DDEV or its credentials. If a changed boundary genuinely needs GraphQL reproduction, document the concrete risk first and use a unique isolated sandbox; otherwise retain existing GraphQL regression tests rather than add another real GraphQL matrix.
- Final local full gates unchanged from trusted `runner-image.yml`: exact Docker ShellCheck command there; `python3 -m unittest discover -s tests/benchmark -p '*_test.py'`; **`tests/run.sh` with no arguments**; `tests/image-smoke.sh m2t-runner:dev`; Docker PHP lint of `tests/benchmark/EnvironmentTest.php` and new PHP helpers; Compose render/no `ports:` using the existing workflow command. Required hosted `test` on exact candidate must pass later; publish skipped on PR remains expected. Do not launch manual hosted benchmarks, change workflows/thresholds or claim existing producer CI verifies #15.
- Overhead evidence: baseline `b682105`, candidate exact SHA; same project source/config/files/filters, runner/toolchain/service identities/resources, cold-vs-warm conditions and isolated Docker host contention recorded. Compare baseline manual sequence, candidate manual sequence and candidate grouped sequence; also equivalent one-command selected set for coverage equivalence where supported. Report elapsed by phase, JUnit/cases/assertions/skips, setup duplication, aggregation cost and total. Reuse comparable evidence; a small sample is provisional, not a gate quota or durable speed claim. No performance budget or invented benchmark is introduced.
- After implementation only: requirement→code→test verification, official strict validation, archive/sync on this feature branch, prepare-pr, independent audits. Installed OpenSpec1.16.1 lacks an automated implementation verifier: mark it NOT RUN and supply the manual matrix, never invent a verify command. This planning session does none of those runtime/Apply/archive actions.

## Architecture audit

| Boundary / decision | Evidence | Impact / risk | Required action |
|---|---|---|---|
| Project owns intended selection; M2T validates partition | `cmd_test.sh`, runner args/config | New explicit contract; overlap or filtered absence can falsely imply coverage | D1–2/D5 exact sets and observed-vs-submitted distinction |
| Parent vs child authority | `run_registry.sh`, `cmd_runs.sh`, `m2t-run` | Separate schema prevents corrupting delivered v1; parent stricter than fail-open child | D3–6 private control channel, verified artifacts, original exit kept |
| Exclusive source/instance/process lifecycle | `lock.sh`, readonly compose, run tuple | Reentrant deadlock, interleaving or orphan runner | D4/D6 inherited internal lock contract, watchdog and liveness tests |
| Evidence reuse vs mutable installation reuse | v1 fingerprint, snapshot exclusions | Stale code/config/env or secret reads | D7 explicit conservative fingerprint/env equality; ordinary prep unchanged |
| Independent retention and consumers | `cmd_gc.sh`, v1 export; #33 read-only | Child pruning destroys refs; accidental sensitive exports | Own verified copies; no consumer/pipeline changes |

**ARCHITECTURE OK for proposal**, subject to independent exact-revision planning review and the proving matrix. This is not verification of unimplemented behavior.

## Risks / Trade-offs

- [Larger contract than a command loop] → separate batch schema, narrow integration-only interface and no new retry/parallel/export system; preserve existing execution as child authority.
- [Conservative incomplete coverage for filters or PHPUnit file metadata gaps] → explicit selected/submitted/reported lists, documented limitation, no fabricated pass. Project authors adjust the explicit selected files, not gates.
- [External edits between fingerprint captures / unmanaged sandbox mutation] → stable dedicated source, image/config identities, existing isolation; retain #12 transient-edit caveat.
- [Disk full, parser or Docker loss] → fail closed for aggregate evidence, keep child original exits/live output, atomic/private publication and partial evidence, bounded cancellation.
- [Persistent batch evidence uses disk] → disclose no automatic batch pruning; retain outside instances and require deliberate exact-directory retention action, never broaden existing gc.
- [Group ordering affects consumer fixtures] → no TESTS_CLEANUP/app/DB isolation changes, compare representative equivalent simple/group executions and require consumer full checks. No promise of cross-group state equivalence beyond existing runner preparation.

## Migration Plan

Opt-in additive interface; no migration of old v1 runs or active unrelated changes. Ship new runner receipt helper with the image and negotiate support by capability/receipt presence, never require the new image for existing simple calls. Old image in group mode yields explicit incomplete/unsupported evidence, not fabricated coverage. Rollback uses the existing path-based command and keeps batch evidence readable as JSON; never delete old runs or relax a full-suite gate. No release/deploy action is part of this plan.
