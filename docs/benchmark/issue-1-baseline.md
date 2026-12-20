# Issue #1: exploratory baseline (2026-11-08)

> Project names, local paths and test identifiers are anonymized where applicable.

This is measurement/discovery evidence, **not an approved OpenSpec proposal,
performance limit or implementation**. No runtime, workflow, isolation, cleanup,
OPcache or sandbox policy is changed by this report.

**Outcome: BLOCKED — insufficient empirical evidence for a budget proposal.**
Two reports passed the then-current parser (one fresh instance and one repeat),
but their affected shell timings/timestamps are now **uncertified**, not reliable
calibration samples. A third native test command passed but its timing report
was invalid. Collection stopped rather than repairing reports, changing runtime
or repeatedly running under severe host memory pressure. The later synthetic
diagnosis below supersedes the original assertion that parser acceptance alone
made the first two measurements valid; raw values remain unchanged.

## Scope and prior evidence

- Issue: <https://github.com/rocker-code/m2t/issues/1>.
- Authorization: [decision](https://github.com/rocker-code/m2t/issues/1#issuecomment-6726168263).
- [Historical inventory](https://github.com/rocker-code/m2t/issues/1#issuecomment-6726219438).
- PR #2 introduced the existing phase timers, two-test scenario and bootstrap
  wrapper; #5 selected Blacksmith; #6 added the OPcache experiment, subsequently
  activated by default. Current code, not the original opt-in description,
  determines the unchanged measurement setting (`M2T_OPCACHE_CLI=1`).

Historical attempt-1 evidence, seconds (first/repeat):

| Run | M2T | OPcache | Command wall | Bootstrap | PHPUnit |
|---|---|---:|---:|---:|---:|
| 40447989793 | f4cb664 | 0 | 316.514 / 36.632 | 29.912 / 31.728 | 32.486 / 34.061 |
| 40451116010 | 535e30b | 1 | 221.450 / 21.442 | 17.078 / 18.384 | 18.613 / 19.921 |
| 40451699868 | 535e30b | 0 | 159.760 / 43.508 | 23.720 / 38.425 | 25.809 / 41.259 |

These are **not three replicas**: Intel/gen1 versus AMD/gen2, changed M2T,
OPcache and preparation/cache inputs, with n=1 per condition. The application
was `dd557d509e3059b342bc74ec3ef4d8c69f638d5d`, not this local specimen.
Run 40447487982 never acquired a runner; 40449692071 failed installation without
JUnit. Neither is a successful sample. No historical/local aggregate is valid.

Four artifact ZIPs were downloaded privately before their 2026-11-26 expiry.
Their SHA-256 values match the API digests (integrity, not authenticity or
comparability):

| Artifact | ZIP SHA-256 |
|---|---|
| 12709232405 | `ae1bd7af0fd89d6f39e050200e28e4e4b2c9f8c05589422b0e72abb3130b1970` |
| 12709638900 | `feda4eea0af329555698b8d42e0c5730461f9476fe1569798283e587f62378fa` |
| 12710512709 | `82c9cec0b2392a133929f602ff3b0e5c978468f9519d78cc70b1aab3200b1b1d` |
| 12710653563 | `69a23c54803028affab7e8215df0394024ffbd4926954355142c9275ebea018e` |

## Frozen workload and collection rationale

- Measured M2T: `0f9c12535fcef38356f6d664ea4bea5ee8ab6f43`; clean before
  collection. This documentation commit is not a different measured runtime.
- Application: `ef8cdede65028640094c534202baf8d237681074`, selected because a
  clean standalone specimen already validated for local integration exists.
  This is a new baseline condition, **not** a before/after comparison with October.
- Dedicated disposable clone: `/tmp/opencode/issue1-fixture-baseline`, cloned
  without hardlinks from the retained clean `/tmp/opencode/issue15-fixture-review`.
  No untracked source files or credentials were copied.
- Actual intended bind: only the dedicated clone at `/src:ro`; mutable application,
  generated code, test modules, sandbox and var use instance-specific volumes.
  XDG state: `/tmp/opencode/issue1-baseline-evidence/state`.
- Scenario: existing `tests/benchmark/EnvironmentTest.php`: two read-only checks
  resolving application configuration and counting installed DB modules, two
  assertions. This measures minimum integration lifecycle, not business-suite speed.
- Configuration: `phpunit-rancho.xml.dist`, original bootstrap
  `framework/bootstrap.php`, Magento subscribers, developer mode,
  `TESTS_CLEANUP=enabled`, timezone `America/Los_Angeles`. Explicit scenario path
  selects only these checks; existing suite exclusions are not new optimizations.
- Existing wrapper writes exactly a benchmark XML copy, bootstrap timer PHP and
  `testsuite/M2tBenchmark/EnvironmentTest.php` in the disposable clone. This is
  expected instrumentation, not a runtime feature or a change to source XML.
- PHP memory limit 4G, CLI OPcache 1 (current default), JIT disabled; DB tmpfs 2g,
  OpenSearch heap 512m. No configuration tuning between samples.
- No dump is used: the integration bootstrap installs its own test database.
  Composer credentials are provided only via supported `M2T_COMPOSER_AUTH_FILE`
  to the vendor builder, not read, printed or copied by the measurement agent.
  No home, SSH agent, Docker socket or production credentials are mounted in tests.

### Chosen metric, not a chosen limit

Recommend **repeat PHPUnit phase wall seconds** as the first budget candidate:
it includes mandatory cleanup/install/bootstrap and test execution, while avoiding
image acquisition, Composer network latency and service cold-start noise. It is
directly available in the existing TSV. Keep repeat command wall and bootstrap
as separate diagnostics; the two tiny JUnit case times alone are not a useful
lifecycle regression signal.

This intentionally does not gate image/vendor acquisition, service startup or
snapshot performance. Those remain visible diagnostic phases; a broader end-to-end
budget would need its own comparable cache/setup population, not a second
threshold inferred from the same three PHPUnit samples.

Bootstrap and case timings are nested inside PHPUnit, which is nested in runner
and command wall time. **Do not sum them.** Wall minus JUnit is not pure bootstrap.
The wrapper does not isolate installation from cleanup/initialization.

The plan was to use the existing wrapper serially three times on the same instance,
without changing its cleanup. Its first invocation's `first` is the only fresh
instance observation; later wrapper outputs named `first` are actually further
warm-instance runs. Compare `repeat` from each invocation as three planned local
replicas of the same condition; retain the intervening runs too. Shared immutable
image/vendor reuse is allowed only with the same content/key. Do not delete OS,
Composer or image caches to manufacture a "cold total". Fresh-instance total
remains n=1 and cannot estimate fresh-run dispersion.

This plan was **not completed**: the wrapper rejected the first run of its second
invocation. No second repeat or third pair was attempted after that diagnostic.

The host is an Intel i7-7500U (2 cores / 4 threads), 15.01 GiB RAM, a shared desktop
with the original DDEV running. Initially about 2.6 GiB was available with swap
nearly full; initial memory pressure was low. Host memory/pressure/load sampling
is retained, but it is neither a peak-memory guarantee nor proof of an idle host.
Tests are serialized; no hosted dispatch or paid run is part of this collection.

### Input hashes (SHA-256)

| Input | SHA-256 |
|---|---|
| Application `src/composer.json` | `1b229450c8624fa31d440bfe2669bab720710e1f1b39e9d676f1834164ff3a54` |
| Application `src/composer.lock` | `33ebf631dc3067d0920871a4abe17cc946bfab562fdc6b72b8a2e4f412d4e7f9` |
| Application `phpunit-rancho.xml.dist` | `fa7b17eed6cb488e6f85c0701035e84a186e8bfb06544b547b8c11f1a6519a1d` |
| Application `phpunit.xml.dist` | `b87a7fa8667e3f645fa041dcfe8d0e428bbdaf4e81c5dc91467929d9d9f4f4c1` |
| Application `app/etc/config.php` | `ffeebcac1e015f7b9a3a0e16cc09fd9ba2abcaf59b76c81d065f1d6c1816f83a` |

Image built through the existing CLI's content-hashed acquisition path, from
unchanged current source:
`sha256:72ad943c090a6759c0137c908df71218ff44b35d049f3ef2a76ef92d41557d3c`.
Dockerfile base tags are mutable; this concrete image ID, not a future rebuild
from the same Git SHA, identifies the local condition.

Service manifest digests resolved locally before execution (actual container
image identity must also match):

| Service | Repository digest |
|---|---|
| MariaDB 11.4 | `mariadb@sha256:d1891ede5a559f1086f55053bb8cc1569b0298338c4d72d71725a7f74f6ba620` |
| OpenSearch 3 | `opensearchproject/opensearch@sha256:3b55f6b6249cfdb92b52ee59adc8a266203ba9ef9f5d82544fad6f1af2f3609e` |
| RabbitMQ 3.13 | `rabbitmq@sha256:d7af1c87c5f1eda13fcfca06db452bf3aeab6619fc3358b68535c0c02c4e52bc` |

Composer lock selects Magento Open Source 2.4.8-p4 and PHPUnit 10.5.63.
Host collection tools: Python 3.14.8, Bash 5.3.9, Git 2.55.0, Compose v5.7.0.
Runner queries confirmed PHP 8.4.27 and Composer 2.11.1; actual service container
IDs matched the preflight image IDs. Actual runner bind inspection confirmed
`/tmp/opencode/issue1-fixture-baseline:/src:ro`, no other bind mounts.
Vendor entry: `m2t-vendor-ac137dcf07e82905`, derived by the unchanged CLI from
the two Composer file hashes and concrete runner image ID. First preparation
built this entry; subsequent measurements must reuse the same completed entry.
The shared Composer download cache was not reset or certified empty: even the
first observation is not a fully cold total.
Scenario SHA-256:
`e58c79135007f91507693564b17d94b14b7a176d81111d09f6aa74295d78c0db`.
Wrapper SHA-256:
`287ee3297cf628e4affdd42bec7f75a30bb9ab4f32a5c7f934392cd0ba4e9992`.

## Actual results and exclusions

All values below are seconds. The first two rows were parser-accepted, but are
not certified baseline measurements after the date-format diagnosis. Each native
command passed **2 tests / 2 assertions**, no
failures/errors/skips. This is three executions of two unique tests, not six
distinct tests or a full application suite.

| Output | Condition | Command wall | PHPUnit | Bootstrap | JUnit cases | Native / wrapper exit |
|---|---|---:|---:|---:|---:|---|
| `pair-1/first` | Fresh instance; image acquired, vendor built, services started | 556.487119 | 137.813 | 119.638164 | 2.446323 | 0 / 0 |
| `pair-1/repeat` | Same instance and completed vendor; cleanup enabled | 152.348779 | 141.248 | 130.889815 | 0.281128 | 0 / 0 |
| `pair-2/first` | Further warm-instance run, **invalid report** | 77.458619 | 68.258* | not accepted | not accepted | 0 / 1 |

`*` Forensic TSV value only, **not an accepted baseline observation**. The
wrapper failed while parsing `prerequisites = 0.-274` with
`ValueError: could not convert string to float: '0.-274'`. It did not reach its
JUnit/bootstrap validation for that command. Native run registry/JUnit separately
establish the functional pass; a forensic bootstrap copy was retained privately.
No phase was clamped, dropped, replaced with zero or reconstructed as a valid report.

| Setup phase (uncertified shell durations) | Fresh first | Parser-accepted repeat |
|---|---:|---:|
| Image | 2.905 | 0.262 |
| Vendor | 336.267 | 1.613 |
| Lock wait | 0.138 | 0.107 |
| Services | 66.661 | 0.857 |
| Snapshot | 4.539 | 1.851 |
| Platform | 1.558 | 1.194 |
| Database provisioning | 0.111 | 0.077 |
| Install configuration | 0.749 | 0.230 |

The largest reported fresh preparation phase was vendor construction. The repeat
was dominated by PHPUnit, with bootstrap nested inside it. These are observations,
not an improvement claim or proof of the cause of historical timing differences.
**Parser-accepted repeat n=1; certified comparable repeats n=0.** Dispersion and
a useful multi-sample median are not estimated. Python monotonic command wall,
PHP bootstrap `hrtime` and JUnit are independent sources, not automatically
invalidated by the shell-format defect, but do not replace the affected shell
metric or certify an otherwise comparable benchmark sample.
Do not pool the fresh first or the invalid third command to manufacture n=3.

### UTC boundaries from the native final records

| Run ID | Created | Runner started | Finished |
|---|---|---|---|
| `run-20261108T195258Z-f5e7cc63` | 19:52:58.447Z | 19:59:50.878Z | 20:02:14.677Z |
| `run-20261108T200217Z-fd77b11c` | 20:02:17.766Z | 20:02:24.124Z | 20:04:49.890Z |
| `run-20261108T200607Z-5a6b0452` | 20:06:07.294Z | 20:06:12.741Z | 20:07:24.545Z |

All dates are 2026-11-08. Native millisecond fractions above are preserved raw,
not certified accurate. Wrapper command wall uses Python monotonic time; native
record timestamps and TSV timers use wall clock and have different boundaries.
Do not replace one duration with the other.

### Diagnosis and stop rationale

1. **Invalid measurement, not application failure:** the existing phase timer
   (`common.sh`, `m2t_timing_start` / `m2t_timing_record`) subtracts epoch
   milliseconds from `date`. The subsequent fixed-instant reproduction below
   identifies a date-format defect capable of producing exactly `0.-274` without
   backwards real time. Chrony/timedatectl reported synchronized
   time; a subsequent 30-second realtime-versus-monotonic probe (301 samples)
   saw no backwards delta and only about 33 microseconds disagreement per interval.
   No contemporaneous clock-step evidence was recovered. Confidence in the
   formatting defect/mechanism is **high**; attribution to this original event
   is **probable, not definitive**, because its raw endpoints were not logged.
   Do not label it a proven NTP step, fix runtime in this report, or retry blindly
   until a report happens to pass.
2. **Resource suitability:** 69 host samples from 19:54:17Z to 20:11:20Z included
   just **241180 KiB (~235.5 MiB) available** at 20:04:18Z, during the accepted repeat.
   Memory PSI `some avg10` reached **43.15%**, swap was nearly full, and swap I/O
   occurred. The sampled `oom_kill` counter did not increase (not a peak/OOM
   guarantee outside the sampled window). This is a pressure-contaminated desktop
   observation, not a stable low-contention calibration host. The slow accepted
   repeat remains in the evidence; it is not discarded as an inconvenient outlier.
3. **Cost/scope:** the first pair already ran for approximately 12 minutes; a
   third native command was then measured. Further heavy repeats would not resolve
   the invalid timer or transferability gap. Stop after diagnosis,
   rather than change clock settings, reduce services/memory/cleanup, substitute
   another timer or add a report/budget guard in an exploration-only session.

### Safe synthetic date-format diagnosis (no benchmark or clock-setting change)

Durable diagnosis: [issue comment](https://github.com/rocker-code/m2t/issues/1#issuecomment-6726614103).
Planning-session reproduction used the unchanged runtime helper in this branch;
no production patch, application access, new dependency or host setting change.
`date --version` returned `date (uutils coreutils) 0.12.0`.

Run these read-only commands for each fixed instant:

```bash
date -u -d @1794168367.070 +%s%3N
date -u -d @1794168367.426 +%s%3N
date -u -d @1794168367.070 +%s%N
date -u -d @1794168367.426 +%s%N
```

Outputs, respectively: `1794168367700`, `1794168367426`,
`1794168367070000000`, `1794168367426000000`. Truncating six trailing
characters from each full-width output yields `1794168367070` and
`1794168367426`: correct delta **356 ms**, versus defective **-274 ms**.
These are synthetic instant conversions, not before/after runtime performance.

| Fixed epoch instant | Host `%s%3N` (defective) | Full `%s%N`, then truncate six digits | Full UTC `%N`, then truncate to milliseconds |
|---|---|---|---|
| 1794168367.070 | 1794168367700 | 1794168367070 | 2026-11-08T20:06:07.070Z |
| 1794168367.426 | 1794168367426 | 1794168367426 | 2026-11-08T20:06:07.426Z |
| 1794168367.007 | 1794168367700 | 1794168367007 | 2026-11-08T20:06:07.007Z |
| 1794168367.999 | 1794168367999 | 1794168367999 | 2026-11-08T20:06:07.999Z |
| 1794168368.001 | 1794168368100 | 1794168368001 | 2026-11-08T20:06:08.001Z |

For a safe helper reproduction from repository root, source only common.sh and
substitute the clock read, not the timing implementation:

```bash
source skills/m2t-integration-tests/scripts/lib/common.sh
M2T_TIMING_FILE=$(mktemp /tmp/opencode/issue1-clock-synthetic.XXXXXX)
date() {
  if [[ ${1:-} == +%s%3N ]]; then
    command date -u -d "@$instant" +%s%3N
  else
    command date "$@"
  fi
}
instant=1794168367.070
m2t_timing_start
printf 'start=%s\n' "$M2T_TIMING_STARTED"
instant=1794168367.426
m2t_timing_record prerequisites 0
cat "$M2T_TIMING_FILE"
```

Observed `start=1794168367700`, followed by
`prerequisites<TAB>0.-274<TAB>0`. Private synthetic output is retained at
`/tmp/opencode/issue1-clock-synthetic.59ydDK`, not a durable public artifact.
An initial attempt using `/dev/stdout` as the append destination failed in this
tool environment; the reproduction above used a private regular file instead.

Upstream uutils 0.12.0 formatting strips leading zeros before applying the `%N`
width. The actual host fixed-instant outputs establish the relevant mechanism
without relying on an assumed NTP event. No evidence supports variable clobber
or timer concurrency; native TSV and persistent mirror agreed. GNU runner date
may be unaffected. Numerically plausible host phase durations and UTC fractions
can still be distorted, so parser acceptance does not certify their precision.
Do not rewrite, clamp, discard or retrospectively repair any raw sample.

The narrow proposed prerequisite is
`openspec/changes/portable-millisecond-instrumentation/`: use full-width output
and explicit truncation across affected epoch/UTC consumers, preserve civil
clock semantics, schemas, phase boundaries, statuses, cleanup and invalid-report
rejection. This is a planning contract, not an implemented fix or budget policy.

### Source identity and cleanup verification

All 11820 tracked regular-file inputs retained their recorded hashes, modes,
owners and groups. The three instrumentation file hashes were unchanged after
the second wrapper preparation. The retained source clone remained clean; the
original dirty consumer checkout's HEAD/status/diff hashes matched the preflight,
and no original/DDEV mount or lifecycle operation was used.

The native registry conservatively marked code identity `unavailable`, reason
`ignored-copied-input`: application integration `.gitignore` ignores `/*.xml`,
including the generated benchmark XML. **Do not present the native fingerprint
as exact proof.** The external manifest explicitly includes that XML and the
other two generated files; the ignored-file inventory found only that XML.
No ignore rule, index or runtime code was changed to suppress this warning.

Instrumentation SHA-256:

- XML: `0a5f0e488a1f16ba0391f6ef5c34ce90ea8c63f85a340cc2431ddb0ecb1a8424`.
- Bootstrap PHP: `3a594632f364ba2d26f23ad141fa628f820ed5f3c5ee9e67094ec0d475de543b`.
- Scenario PHP: `e58c79135007f91507693564b17d94b14b7a176d81111d09f6aa74295d78c0db`.

Post-fixture content identity:
`f5275d6930ba6c87ee6b7f2288a192ea07809521e9faf4f40c5488d98c041f2d`
(SHA-256 of canonical compact JSON mapping sorted relative paths to content
SHA-256, all tracked regular files plus the three instrumentation files; full
manifest retained privately). This is a content identity, not the unavailable
native fingerprint or a claim about Git metadata/host runtime state.

The existing `m2t --worktree /tmp/opencode/issue1-fixture-baseline down` completed
with exit 0 after all three native runs were terminal. Label-based verification
found no own containers, volumes or networks afterwards. The host monitor stopped.
DDEV containers were retained; shared image/vendor/Composer caches and both
disposable source clones were retained. The issue worktree is retained for the
coordinator, not removed. Existing benchmark helper unit tests: **4 passed**;
no runtime feature, required full-suite validation, hosted CI or budget test was run.

## Transferability and remaining empirical gate

Three local repeat samples can estimate this host's **within-instance** median
and observed range. They cannot estimate between-runner variance, tails, a
false-positive rate, Blacksmith generation differences or a reliable hosted
performance threshold. The original DDEV and desktop remain potential contention;
OS/page cache warmth is observed indirectly, not reset or certified.

Before a numeric hosted-budget proposal, obtain comparable current-runtime
measurements on the intended hosted pool: same immutable app/image/vendor and
service digests, effective settings and scenario; distinguish hardware generations
and actual image/vendor hit/miss. Start with at least three independent compatible
runner allocations using already-authorized runs when available, each containing
the existing first/repeat pair. Do not merge first/repeat into a sample population
or request repeated paid dispatches merely to meet a quota. If the provider cannot
guarantee one hardware cohort, collect/identify each supported cohort separately
before deciding whether separate references are required.

Report median, min/max, absolute range and range/median for each condition; retain
every failed/invalid attempt separately, and never discard a valid slow sample
just because it is inconvenient. A reviewed future proposal must explain how
empirical variation, an independently checked calibration window and uncertainty
produce its tolerance. Three values do not support a P95/P99 or an automatic
"median times arbitrary multiplier" policy. No numeric limit is proposed here.

The guard must distinguish valid-but-slow, functional failure, infrastructure
failure and invalid reports. Slow runs must retain reports/logs; malformed,
missing, wrong-scenario, failed or skipped-test reports cannot pass a budget.
Validate effective cleanup and OPcache identity before comparisons. Preserve
original failure precedence and mandatory cleanup; performance success must
never turn a functional or report-validation failure into success.

OpenSpec has the existing `benchmark-phase-timings` and
`cli-opcache-experiment` changes and the new narrow instrumentation prerequisite,
not an issue-1 budget contract. Existing live
observability/readiness/snapshot/lifecycle requirements remain obligations to
reuse, not modify for speed. A future separate budget change needs normal proposal
review/validation and fresh Apply. This report does not complete those gates.

### Preservation inventory

| Obligation | Existing mechanism/proof | Retained boundary |
|---|---|---|
| Fixed useful workload | Versioned EnvironmentTest; explicit scenario path; JUnit two cases | Do not substitute case count or an empty/skipped scenario for the two assertions |
| Service readiness | Existing integration Compose runner/DB/search/AMQP healthchecks and bounded recovery | No service disabled, timeout/retry expanded, host port published or DDEV service reused |
| Source/sandbox isolation | Unique disposable source path; read-only bind; per-instance mutable volumes; existing snapshot exclusions | No original-source mount, runtime-secret copying or sandbox-cleanup bypass |
| Clean installation semantics | Source XML and measured bootstrap `TESTS_CLEANUP` | Repetition reuses containers/vendor, not a newly introduced persistent clean-install shortcut |
| Functional status and report validity | Existing CLI exit propagation; wrapper rejects missing phases, failed/skipped/wrong-count scenario or wrong OPcache | Future slow classification must not overwrite earlier failures or accept invalid reports |
| Evidence retention | Local wrapper files and persistent private run registry; hosted workflow already uploads on `always()` | Retain failed attempts and partial reports; no workflow or artifact-consumer change here |

There is no optimization candidate/baseline speedup comparison in this exploration,
and no coverage consolidation or changed discovery. Existing first/repeat behavior
is reused to characterize one condition, not to claim a performance benefit.

## Evidence storage

Private evidence root: `/tmp/opencode/issue1-baseline-evidence` (not a durable
cross-machine artifact URL). It holds commands, local reports, input identities,
resource snapshots/series, fixture manifests and historical ZIPs. Logs/ZIPs may
contain private application diagnostics: **do not attach their raw contents**.
This tracked report and the issue summary are the shareable durable evidence.
No claim is made that a local temporary directory is permanent storage.

## Exact handoff / readiness

CI performance audit: **DIAGNOSED** formatting mechanism; **INSUFFICIENT EVIDENCE**
for budget calibration. Numeric-budget exploration remains **BLOCKED**; the
separate prerequisite is specified for independent plan review, not Apply.
No numeric-budget proposal, Apply or owner-approval request was created.
No unresolved product decision is being disguised as an evidence gap.

Next prerequisites, in order:

1. Independently review the narrow instrumentation prerequisite and validate its
   exact revision before a fresh implementation session. Synthetic diagnosis is
   complete; it does not certify the original endpoints or authorize this planning
   session to patch runtime. Preserve rejection of malformed/backwards intervals.
2. Resume only with sufficient existing resource headroom/low contention, without
   stopping DDEV or modifying user applications. Obtain at least three comparable
   valid local repeats with recorded inputs/cache/resource conditions. Preserve
   these slow parser-accepted-but-uncertified and invalid attempts instead of
   overwriting their directories. Collect only after instrumentation correctness
   is verified; do not include the old affected values as certified repeats.
3. For a **Blacksmith** limit, obtain independent compatible current-runtime
   hosted allocations as described above; local laptop repeats alone cannot
   replace that missing variability evidence. This session authorizes no paid or
   hosted dispatch and has started none.
4. Only then derive and review the numeric limit/tolerance and failure/reporting
   contract through the normal proposal gate, followed by fresh Apply. Do not
   infer a threshold from the single 141.248-second repeat or from October runs.
