# Implementation verification

Approved contract: `95edd2526842117b2761c5a1aa2362fc8832c92f`,
[independent approval](https://github.com/rocker-code/m2t/issues/1#issuecomment-6726840198)
and [PLAN VALIDATED](https://github.com/rocker-code/m2t/issues/1#issuecomment-6726845458).
Fresh Apply used the installed `openspec-apply-change` workflow, official
`openspec status` / `instructions apply` and its actual context files. No shell
slash command was simulated. Runtime base is `0f9c12535fcef38356f6d664ea4bea5ee8ab6f43`.

## Manual scenario-to-code-to-test matrix

All script names below are under `skills/m2t-integration-tests/scripts/lib/`.
All Bats coverage is in existing default-discovery suites, not a new harness.

| Approved scenario / concrete risk | Implementation | Proving evidence |
|---|---|---|
| uutils leading zeros `.070/.007/.001`, 356 ms advance | `common.sh` full `%N`, validated bounded epoch string, truncate before base-10 arithmetic | `cli/timings.bats`: canned full-width regression vectors and real GNU fixed-instant conversion; native host uutils fixed vectors |
| second rollover, sub-ms truncation, equal endpoints | shared clock readers / elapsed formatter | `cli/timings.bats`: 2 ms rollover, equal `0.000`; explicit and mirrored TSV byte equality |
| genuine negative intervals, single sign, >1 second | `m2t_clock_seconds`, same endpoint API in registry | `cli/timings.bats`: `-0.356` / `-1.002`; `cli/run-registry.bats`: signed integer capture/run deltas |
| unreadable, malformed, multiline, unsupported or oversized observation | shared readers reject before arithmetic, generic warning without raw bytes; empty failed endpoint stays invalid | `cli/timings.bats`: failed/nonnumeric/literal/short/multiline/oversized reads and recovered intervals; extra trailing newline rejected rather than command-substitution trimming it |
| invalid TSV must remain rejected benchmark evidence | no parser policy change | `benchmark/report_test.py`: actual `main()` TSV path with synthetic process output; negative/`invalid` raise, corrected `0.356` accepted; raw TSV/log and child status retained, including child 2 precedence |
| owned stage stack independent of sequential state, one EXIT result, status/streams/cleanup | `common.sh` guards only instrument reads, preserves ownership and stack | `runner/lib.bats`: invalid-clock EXIT matrix 0/2/69/130 and nested backwards clock; `cli/progress.bats`: command status/separate streams/phase retention; existing bare failures and ownership tests retained |
| inline GraphQL prerequisites and lock boundaries / mirror equality | `cmd_graphql.sh` replaces both endpoint pairs only | `cli/graphql-command.bats`: 356 ms prerequisite / 1 ms lock, exact matching reports and preparation 78; malformed read keeps preparation status; existing lock, hygiene, discovery and streaming tests retained |
| readiness status and one AMQP retry unchanged | `instance.sh` same diagnostic observation points | `cli/readiness.bats`: 356 ms recovered duration, malformed duration unavailable with status 69, exactly two proofs/one restart; existing failure/redaction/service-call assertions retained |
| UTC `.070Z`, capture/run integer deltas and no fabricated telemetry publication | `run_registry.sh` delegates UTC, guards all required observations and both numeric endpoint pairs | `cli/run-registry.bats`: 356 / -356, malformed init, update/finalization preserving prior record bytes and original 2; `cli/runs.bats`: corrected UTC through query/export/verify |
| query read failure hidden by outer printf / conditional errexit context | `cmd_runs.sh`, registry reconciliation and `cmd_batch.sh` obtain guarded locals before rendering timestamp | `cli/runs.bats`: JSON list, human/JSON show, isolated human-show second read; `cli/groups.bats`: failed/malformed human/JSON queries and real renderer under `set -euo pipefail` with conditional caller |
| mandatory batch evidence is not optional telemetry | `cmd_batch.sh` initial/final guards, no retry after failed finish/render, unsuccessful final publication cannot leave the just-created successful final snapshot | `cli/groups.bats`: initial creation/real-render failure launches no child; finish/render/publication failure after 0 yields 69, no new passed root/final attempt; later clock read recovery does not erase failure; finish failure preserves child 76 / applicable cancellation 130 |
| v1 schema, identity, liveness, integrity, export, equivalent-input resume | no schema/type/state/input/identity/liveness change | corrected UTC run/batch tests plus existing complete `cli/run-registry.bats`, `cli/runs.bats`, `cli/groups.bats`, `runner/groups.bats`; prior evidence and existing assertions retained |

Automated implementation verifier: **NOT RUN**. Installed OpenSpec 1.16.1 has
no implementation-verifier command (`openspec --help` inspected); the explicit
manual matrix above is the supported fallback, not a claim that a verifier ran.

## Scope / residual limits / rollback

Runtime changes are confined to the six inventoried shell libraries. No new
runtime dependency, workflow/CI limit, numeric budget, OPcache setting, sandbox,
cleanup/locking policy, host setting or Magento boundary changed. No tests were
removed, weakened, skipped or excluded. Shared helpers are already copied into
the runner; verification must rebuild and bind the image's common.sh bytes.

Runtime `%3N` audit finds no remaining affected call. The explanatory comment,
historical docs/archives and standalone `tests/live/run-registry.sh` experiment
are intentional exclusions. Progress uniqueness tokens, second-only GC/IDs,
Python monotonic and PHP hrtime clocks remain untouched. No host/runner mixed
clock subtraction or monotonic guarantee was introduced.

The immutable base helper with native uutils 0.12 fixed instants reproduced
`prerequisites<TAB>0.-274<TAB>0`; corrected native full-width observations produce
`0.356`, `.070Z`, `.007Z`, `.001Z` and the 2 ms rollover. These are synthetic
correctness proofs, not new performance samples or evidence of speedup. Civil
clock jumps remain possible; positive distortion cannot be ruled out from two
observations. Original event attribution remains probable, not proven.

`docs/benchmark/issue-1-baseline.md` and private raw baseline evidence are
unchanged. Old affected measurements stay uncertified; no values were repaired,
clamped or promoted. Issue #1 stays open: multiple certified comparable local
samples under suitable resources and independent compatible current hosted
variability evidence remain missing. No heavy Magento benchmark, source/auth/
DDEV lifecycle operation or manually dispatched paid job was needed or run.

Rollback is a scoped normal reviewed revert of this prerequisite's code/tests
and spec additions; preserve original reports, keep affected measurements
uncertified and numeric calibration blocked. No stored-record migration exists.

Final gate results and exact committed-head/input/image binding are recorded
in the PR and private `/tmp/opencode/issue1-clock-review-evidence` handoff. An
initial diagnostic test attempt whose mounted inputs changed during iteration
is explicitly invalid as final proof; its log is retained. The initial
ShellCheck SC2015 failure is retained separately from the corrected final gate.

Local final gates: **PASS** — focused D4 command 152 Bats; complete `tests/run.sh`
233 Bats (211 retained + 22 new); benchmark unittest discovery 5 tests (4 retained
+ 1 new); exact trusted-workflow ShellCheck arguments/exclusions; rebuilt runner
image smoke; benchmark PHP syntax; Compose rendering without host ports; and
`git diff --check`. All tracked runtime/runner/test input hashes match before
and after the gates. Runner image
`sha256:16c9cc23370bc03a08ba212b5fe06eb037a71faa83cb3218a3579a3368302879`
contains common.sh SHA-256
`9092d0adacb89cd20486ab9f8a0c568bbc5432a36b48551148f5c87bba52fb9a`,
equal to the tested host source. No runtime/test edit followed these gates;
subsequent changes are task evidence and attempted approved spec synchronization.

## Historical closeout blocker — resolved by reviewed editorial revision

The active change passes `openspec validate portable-millisecond-instrumentation
--strict`, but `openspec validate --specs --strict` after synchronization exits 1:
`test-run-observability` requirement **Reports and exit codes preserved** has a
505-character description, exceeding the live-spec validator's 500-character
limit. That description is byte-identical to the approved delta at `95edd252`;
this is a contract-artifact validation mismatch, not a code/test failure. All
nine changed requirement blocks match the approved deltas; untouched requirement
blocks, titles and Purpose sections are preserved. Live specs passed strict
validation before this synchronization.

Archive was **NOT RUN**: the fail-fast closeout command stopped at the failed
synced-spec strict gate before reaching `openspec archive`. No archive directory
was created. PR preparation, commit, push and hosted CI were **NOT RUN**. The
implementation and exact synchronized specs remain uncommitted in the reserved
issue worktree for coordinator recovery, with private diff/input snapshots.

Next action: coordinator resolves the description-length artifact without losing
any approved behavior, obtains the required exact-revision review/validation,
then resumes strict sync/archive and PR preparation. Do not silently trim or
rewrite the frozen contract merely to bypass the failed gate. Code proof can be
reused only if its complete recorded runtime/runner/test inputs remain identical.
This blocker requires no new numeric limit, heavy benchmark or owner policy choice.

### Resolution and resumed closeout

The coordinator committed only the redundant-word removal `current ` in the
frozen delta: description 505 → 497 characters, with all scenarios/obligations
unchanged. Repinned contract: `6b7675f9d4799f9332d045cd8c76c7aaf72051db`,
[independent editorial approval](https://github.com/rocker-code/m2t/issues/1#issuecomment-6727280298)
and [resumption gate](https://github.com/rocker-code/m2t/issues/1#issuecomment-6727283566).
The original semantic/R1 approval remains explicitly applicable. The live spec
received that exact editorial change, without any other behavioral rewrite.

On resumption every recorded runtime/runner/test input checksum still matches
the successful before/after manifests; runner/test/ShellCheck image IDs are
unchanged, and a fresh container read confirms the actual runner common.sh hash.
Therefore the 233 full / 152 focused Bats, 5 Python and all static/image gates
are reused as exact-input evidence, not claimed as newly executed runs. No
runtime/test edit occurred. The earlier blocked state above remains historical;
current strict/archive results and final committed-head binding are recorded in
the PR and private handoff. Hosted PR CI is separate exact-head evidence, not a
benchmark or certification of historical baseline measurements.

Resumed closeout **PASS**: `openspec validate --all --strict` before archive;
official `openspec archive portable-millisecond-instrumentation --yes
--skip-specs` after the approved deltas had been synchronized inline; global
strict after archive (11 items, zero failures); archived-task strict (7 archived
changes, zero failures). Inspection confirms proposal/design/planning evidence,
configuration and all three archived deltas match the approved `6b7675f` bytes;
all 11 tasks are checked, every archived requirement matches its live spec,
and unrelated requirements/Purpose/title remain untouched. The previous 505
character blocker is resolved, not waived. Only this prerequisite was archived.

CI-performance **self-review** (not independent audit): this is an instrumentation
correctness change, not an optimization. Existing discovery, all 211 behavioral
tests, workflow jobs/arguments/exclusions, services, permissions and artifact
consumers remain intact; 22 bounded synthetic Bats and one Python parser test
add proof without Magento setup. One date subprocess remains per observation,
with no new runtime dependency. No speedup/runner-minute benefit is claimed or
measured; old timings remain unsuitable for calibration. No additional benchmark
is justified by this unchanged runtime boundary. Independent PR review remains
required before any merge, and this implementation session does not merge.
