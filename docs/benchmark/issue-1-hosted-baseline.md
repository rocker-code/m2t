# Issue #1: limited hosted baseline (2026-11-08)

This report records collection with the existing manual benchmark, not an
approved numeric performance budget, optimization or OpenSpec proposal.
The [earlier local/historical report](issue-1-baseline.md) is preserved unchanged;
its uncertified local shell measurements are not pooled with these hosted runs.

**Outcome: BLOCKED for numeric-budget proposal — useful provisional evidence,
not three compatible calibration allocations.** All three permitted runs passed,
but the pool supplied AMD/gen2 twice and Intel/gen1 once. No fourth dispatch or
retry was attempted. Exact service image identities and CPU models remain
unrecorded by the existing workflow. Do not pool the hardware cohorts or claim
`READY FOR PROPOSAL` / `PLAN_VALIDATED` from these observations.

## Authorization and frozen inputs

- [Cost/collection decision](https://github.com/rocker-code/m2t/issues/1#issuecomment-6727746560):
  initially one run, at most three total, serialized, no retries or paid extras.
  Stop on unexpected quota/cost information. No workflow, runner size, add-on,
  billing/payment, cache configuration, cleanup or sandbox-policy changes.
- Owner-supplied dashboard captures on November 8 showed 1,650/3,000 normalized
  2-vCPU minutes used, 1,350 remaining; usage US$6.92 fully discounted and due
  US$0.00, with no payment method. These are observed captures, **not real-time
  billing verification or a guarantee about future charges**.
- Existing runner label `blacksmith-4vcpu-ubuntu-2404`, operational job timeout
  35 minutes. Estimated ceiling: 70 normalized credits/job, 210 for all three,
  leaving 1,140 of the observed allowance even at that ceiling, absent other
  consumption. These are planning estimates, not provider-metered charges.
- Explicit dispatch branch `issue-1-performance-budget`, never `main`; measured
  M2T SHA `3655d402a2221feca7d200e3186951f4c8855eb3`. Clean local checkout and
  exact remote head verified before collection. Tree equality with PR #22 merge
  `9c20c01d18867b64617f2994551354af44c185a3` verified after fetching that commit.
  The portable-clock prerequisite is delivered; that does not certify old data.
- Fixture input `ef8cdede65028640094c534202baf8d237681074`, not default `main`.
  Fresh Actions checkout only; no original checkout/DDEV, local runtime files,
  credentials or private environment copied. Composer uses the existing supported
  builder and repository secrets; secret values were never read by the collector.
- `opcache_cli=1`, unchanged current default. Existing two-test/two-assertion
  read-only `EnvironmentTest.php`, blob
  `4281912eef1d262b159b6002e7033b3a35b6d8b1`. Application XML preserves
  `TESTS_CLEANUP=enabled` and developer mode; original bootstrap
  `framework/bootstrap.php`. The existing wrapper adds only its three disposable
  instrumentation files, preserving the source XML.
- Configuration defaults remain PHP memory 4G, DB tmpfs 2g, OpenSearch heap 512m.
  Actual PHP/OPcache/image/cache identities must be checked per run, not inferred
  from a label or mutable Docker tag. No local heavy benchmark was started.

### Source SHA-256

| Input | SHA-256 |
|---|---|
| `.github/workflows/benchmark.yml` | `f6851ab51af61bfef0d4850a19b2c52c421d226c9ef4edfa0fbc3dafc59240f9` |
| `tests/benchmark/run.py` | `287ee3297cf628e4affdd42bec7f75a30bb9ab4f32a5c7f934392cd0ba4e9992` |
| `tests/benchmark/EnvironmentTest.php` | `e58c79135007f91507693564b17d94b14b7a176d81111d09f6aa74295d78c0db` |
| `runner/Dockerfile` | `e38a0db97656edc0d2cfa3c9b42ef6e7ff20a7b6f8cb2bf5dfaae15d89022e42` |
| Integration Compose | `d561dd8c50a87a7d5d630d1d0662dca61dad06ce6bbeeabee8e7ad06709c4ebb` |
| `scripts/lib/common.sh` | `9092d0adacb89cd20486ab9f8a0c568bbc5432a36b48551148f5c87bba52fb9a` |

## Measurement interpretation

Each independent allocation contains one fresh-instance command and one repeat
on the same containers/vendor, with mandatory cleanup/install/bootstrap retained.
They are separate conditions, **not two independent replicas**. Image/vendor
preparation, services, snapshot and PHPUnit timings are recorded separately.
Bootstrap and JUnit case times are nested in PHPUnit, itself nested in command
wall time; never sum these overlapping durations. Queue, step/job elapsed and
runner-minute estimates have different boundaries from measured command time.

Only valid comparable observations may be aggregated by condition and hardware/
toolchain/image/cache cohort. Retain every failure/invalid sample separately;
never exclude a valid slow run to improve a summary. Three samples cannot prove
P95/P99, a false-positive rate or justify an arbitrary median multiplier. The
repeat PHPUnit phase remains a candidate metric, not an approved budget.

## Collection results

All dates/times below are UTC, November 8, 2026. All runs used the measured M2T
SHA and explicit inputs above, event `workflow_dispatch`, attempt **1**. Each
has one `benchmark` job; **every job and step concluded `success`**, including
artifact upload, instance cleanup and both checkout post-steps. A single bounded
watcher followed each run; it ended before the next dispatch. The final inventory
showed no active benchmark. Each dispatch was preceded by a private planned-input
ledger, remote-head check and inventory; lag did not cause a repeated write.

| Run | Created | Job start–end | Job seconds | Created→API final update | Hardware |
|---|---|---|---:|---:|---|
| [42528505540](https://github.com/rocker-code/m2t/actions/runs/42528505540) | 22:06:04 | 22:06:10–22:09:36 | 206 | 213 s | AMD/gen2 |
| [42528920203](https://github.com/rocker-code/m2t/actions/runs/42528920203) | 22:10:47 | 22:10:53–22:13:55 | 182 | 189 s | AMD/gen2 |
| [42529275805](https://github.com/rocker-code/m2t/actions/runs/42529275805) | 22:14:55 | 22:15:01–22:17:49 | 168 | 175 s | Intel/gen1 |

Created→job-start was 6 s for each run, a scheduling proxy, not a precise
provider acquisition timer. `run_started_at` equals `created_at` in the API and
must not be mistaken for actual runner allocation time. API step timestamps have
second resolution; equal start/end seconds do not mean zero work.

### Complete step ledger

| Step (API number) | Run 1 start–end | Run 2 start–end | Run 3 start–end |
|---|---|---|---|
| Set up job (1) | 22:06:11–22:06:11 | 22:10:54–22:10:54 | 22:15:01–22:15:02 |
| Set up runner (2) | 22:06:11–22:06:11 | 22:10:54–22:10:55 | 22:15:02–22:15:02 |
| Checkout M2T (3) | 22:06:11–22:06:12 | 22:10:55–22:10:56 | 22:15:02–22:15:03 |
| Validate credentials (4) | 22:06:12–22:06:12 | 22:10:56–22:10:56 | 22:15:03–22:15:03 |
| Checkout fixture (5) | 22:06:12–22:06:15 | 22:10:56–22:10:59 | 22:15:03–22:15:06 |
| Measure pair (6) | 22:06:15–22:09:30 | 22:10:59–22:13:49 | 22:15:06–22:17:43 |
| Upload (7) | 22:09:30–22:09:32 | 22:13:49–22:13:50 | 22:17:43–22:17:44 |
| Remove instance (8) | 22:09:32–22:09:33 | 22:13:50–22:13:51 | 22:17:44–22:17:45 |
| Post fixture checkout (14) | 22:09:33–22:09:33 | 22:13:51–22:13:52 | 22:17:45–22:17:46 |
| Post M2T checkout (15) | 22:09:33–22:09:33 | 22:13:52–22:13:52 | 22:17:46–22:17:46 |
| Complete runner (16) | 22:09:33–22:09:34 | 22:13:52–22:13:53 | 22:17:46–22:17:46 |
| Complete job (17) | 22:09:34–22:09:34 | 22:13:53–22:13:53 | 22:17:46–22:17:46 |

The pair step elapsed 195/170/157 s; it includes wrapper metadata queries and
memory snapshots, not just the sum of its two measured commands. Job duration
includes checkout/upload/cleanup; do not attribute all of it to PHPUnit.

### Native measurements and validity

Seconds, rounded only for display; full precision is retained privately and in
the artifacts. Each row passed **2 tests / 2 assertions**, zero failures, errors
or skips, native exit 0. Each pair wrapper also exited 0. All TSV rows were
finite/nonnegative with status 0 and no duplicate phases. Bootstrap reports
confirmed completion, `cleanup=enabled`, OPcache CLI `1` **and enabled**; this is
effective process evidence, not merely a requested input. JUnit identifies the
two expected methods/classes, one assertion each. There were **zero failed or
invalid attempts in this collection**, not six independent replicas.

| Run / condition | Command wall | PHPUnit phase | Bootstrap | JUnit cases |
|---|---:|---:|---:|---:|
| 1 / first, AMD | 167.494429 | 17.901 | 16.395149 | 0.073121 |
| 1 / repeat, AMD | 22.039990 | 19.170 | 17.661849 | 0.074409 |
| 2 / first, AMD | 138.198787 | 20.770 | 19.075679 | 0.085444 |
| 2 / repeat, AMD | 25.848879 | 22.565 | 20.841829 | 0.087140 |
| 3 / first, Intel | 126.706340 | 19.891 | 18.278735 | 0.085615 |
| 3 / repeat, Intel | 24.220955 | 21.249 | 19.638543 | 0.085292 |

### Preparation phases

Each cell is **first / repeat**, in seconds; no nested-phase summation.

| Phase | Run 1 (AMD) | Run 2 (AMD) | Run 3 (Intel) |
|---|---:|---:|---:|
| Prerequisites | 0.055 / 0.033 | 0.079 / 0.044 | 0.074 / 0.036 |
| Runner image | 38.611 / 0.031 | 0.055 / 0.053 | 0.047 / 0.038 |
| Vendor | 95.303 / 0.195 | 100.826 / 0.241 | 90.498 / 0.200 |
| Lock wait | 0.022 / 0.022 | 0.036 / 0.034 | 0.027 / 0.027 |
| Services | 13.287 / 0.563 | 13.816 / 0.591 | 13.780 / 0.574 |
| Snapshot | 0.534 / 0.273 | 0.590 / 0.301 | 0.564 / 0.300 |
| Runner wall | 18.652 / 19.915 | 21.654 / 23.381 | 20.670 / 22.005 |
| Platform | 0.268 / 0.275 | 0.313 / 0.315 | 0.267 / 0.271 |
| Database provisioning | 0.010 / 0.011 | 0.041 / 0.018 | 0.039 / 0.015 |
| Install configuration | 0.034 / 0.033 | 0.043 / 0.044 | 0.035 / 0.037 |

First-run vendor construction is the largest observed preparation phase. Image
construction additionally cost 38.611 s in run 1; subsequent allocations already
had that image. These are measured phase facts, **not** a demonstrated speedup,
cause of hardware variance or evidence that the first total is completely cold.

### Provisional summaries, never pooled across hardware/cache conditions

Only the **repeat** conditions of runs 1–2 match the observed AMD/gen2,
runner-image/toolchain/settings and image/vendor-hit cohort. The table is a
descriptive **n=2 provisional observed-cohort** summary, not a fully frozen-service
calibration: actual service image IDs and CPU models are unavailable. It does not
certify hidden environmental equality or support a durable tolerance.

| AMD repeat metric | n | Median | Min | Max | Absolute range | Range / median |
|---|---:|---:|---:|---:|---:|---:|
| Command wall | 2 | 23.944435 | 22.039990 | 25.848879 | 3.808889 | 15.907% |
| PHPUnit phase | 2 | 20.867500 | 19.170000 | 22.565000 | 3.395000 | 16.269% |
| Bootstrap | 2 | 19.251839 | 17.661849 | 20.841829 | 3.179980 | 16.518% |
| JUnit cases | 2 | 0.080775 | 0.074409 | 0.087140 | 0.012731 | 15.761% |

Intel/gen1 has **n=1 per first/repeat condition**; its values are shown above,
but dispersion is not estimated (a zero empirical range is not stability proof).
AMD first totals have image-build versus image-hit conditions, **n=1 each**;
they are not pooled. There is no n=3 compatible cohort, P95/P99, calibrated
false-positive rate, arbitrary multiplier or numeric budget in this report.

### Runner/provider cache provenance

All allocations report four CPUs, Ubuntu 24.04.4 LTS, rootfs
`ubuntu24-full-x64-081926`, region `us-west`, Actions runner 2.338.2. The first two
report `AuthenticAMD` / `gen 2`; the third `GenuineIntel` / `gen 1`. Distinct VM
names establish separate allocations, not independent cache populations. The
exact CPU model is not emitted. The provider's existing setup hook says it enables
"Blacksmith transparent cache"; the collector did not enable any setting/action.
This is not evidence of a completely cold host or container-pull cache. Public
[pricing](https://www.blacksmith.sh/pricing) includes faster cache downloads;
the provider's [container-cache documentation](https://docs.blacksmith.sh/blacksmith-caching/docker-container-caching#pricing)
describes transparent container caching as free. No paid Docker-layer-cache,
sticky-disk or static-IP action/configuration was added. Actual provider cache
hit/miss and real-time account billing remain unavailable to this collector.

Resolved Actions versions in all three allocations:
`actions/checkout@v4` → `11d5960a326750d5838078e36cf38b85af677262`;
`actions/upload-artifact@v4` → `ea165f8d65b6e75b540449e92b4886f43607fa02`.
This records actual resolution, not a workflow pinning change.

All three artifact metadata files record the **same actual runner image ID**:
`sha256:c791ef63d85036fc2ec906954b57e7dd4d2a1dbbb15ef97bcb2edbbc01631b11`.
Run 1 built local tag `m2t-runner:ff200536c0cc`; runs 2–3 reused an existing image,
and repeats reused it within their job. This concrete ID, not its content-derived
tag or mutable Dockerfile bases, establishes runner-image equality for these
measurements. Vendor key `a444bb68eb198189` was built in **each** first command
and reused as a completed entry in each repeat. No Composer cache was certified
empty; provider image caching crosses allocations. The provider's aggregate
image-cache hashes changed after runs 1–2 and matched after run 3; they do not
identify each effective service container and are not service-digest proof.

PHP 8.4.27 / PHPUnit 10.5.63 were confirmed in every pair. Effective PHP settings
match: memory 4G; OPcache loaded, CLI 1, memory 256 MiB, timestamp validation 1,
revalidate frequency 0, update protection 2, save comments 1, JIT disabled and
buffer 0, blacklist `/usr/local/etc/php/m2t-opcache-blacklist.txt`. DB tmpfs is
`/var/lib/mysql:size=2g` in each metadata file. The initial `/proc/meminfo` reports
16,168,148 KiB total RAM and approximately 15,503,464–15,507,692 KiB available,
with swap unused at that instant. These are not peak memory or no-contention
guarantees; the workflow does not sample PSI/load throughout the run.

Configured services remain MariaDB `11.4`, OpenSearch `3`, RabbitMQ `3.13-alpine`.
The existing artifact/log output **does not record their actual container image
IDs/digests**, nor precise CPU models or host Python/Bash/Docker/Compose and
Composer version strings. Identical tags are not immutable dependency proof;
matching runner content IDs do not prove matching service content. No full
post-instrumentation input manifest or native code fingerprint is exported by
this workflow, so a checkout SHA is not presented as that stronger proof.

## Cost accounting and stopping boundary

No billing/quota/payment warning was found in the three captured logs; incidental
Node.js/action deprecation warnings are not financial warnings. The existing
provider cache hook was investigated read-only, without enabling a paid add-on.
Browser-based account verification was attempted read-only but unavailable:
Browser MCP reported **no browser connected**. No installation, authentication,
payment method or financial setting was changed to obtain access.

| Run | Job seconds | Estimated normalized 2-vCPU minutes | With each job rounded up to whole minutes |
|---|---:|---:|---:|
| 1 | 206 | 6.866667 | 8 |
| 2 | 182 | 6.066667 | 8 |
| 3 | 168 | 5.600000 | 6 |
| Total | 556 | 18.533333 | 22 |

Formula: job seconds / 60 × (4 vCPU / 2 vCPU). These are **internal accounting
estimates**, not provider-metered minutes, invoice lines or proof of zero final
charge; provider billing boundaries/rounding may differ. Relative to the observed
1,350 remaining allowance, the rounded proxy leaves 1,328, while the original
210-credit operational ceiling would leave 1,140, absent unrelated consumption.
Neither number is a fresh account-balance reading. Current billed total remains
**unknown**; the last owner-supplied capture showed due US$0.00. The authorization
does not permit exceeding the free allowance or any future paid attempt.

Exactly **3 dispatches / 3 attempt-1 jobs / no retries** were used. The permitted
limit is exhausted; do not dispatch a fourth job to fill the AMD or Intel cohort.

## Artifacts, checksums and cleanup

Each artifact contains `metadata.json`, `runs.json`, `summary.md`, first/repeat
logs, TSVs, JUnits and bootstrap JSON. Downloaded ZIP SHA-256 matches the offered
GitHub API digest in each case; per-file SHA-256 manifests are retained privately.

| Artifact | Expiry UTC | ZIP SHA-256 (equal to API digest) |
|---|---|---|
| [13635683949](https://github.com/rocker-code/m2t/actions/runs/42528505540/artifacts/13635683949) | 2026-12-08 22:09:31 | `85c7f0234f0ca83b0f5d8f00cfad57d83f3b2e7783debd2961483058496a51db` |
| [13635754273](https://github.com/rocker-code/m2t/actions/runs/42528920203/artifacts/13635754273) | 2026-12-08 22:13:49 | `7288a51a2b0b2d515d2c1e9f27b340f5e6b88bd8a518675632c3be7a3cde3efb` |
| [13636956235](https://github.com/rocker-code/m2t/actions/runs/42529275805/artifacts/13636956235) | 2026-12-08 22:17:43 | `f21af4a7c5a7b769c9655062d992671b6fa9d00c8244e15777e6ae6c9ba2f9b1` |

Every instance cleanup step succeeded and logged removal of its own containers,
network and volumes. The instance name is deterministically the same on the
separate VMs (`m2t-benchmark-fixture-e066abad`), from source path
`/home/runner/_work/m2t/m2t/benchmark-fixture`; this is not evidence of one shared
running DB. Provider completion hooks also cleaned dangling volumes. No local
heavy containers, benchmark services or source changes were created; original
The original checkout, DDEV, retained local evidence/clones and shared caches were untouched.

Only this new documentation file is committed. Existing helper unit tests:
**5 passed** (`python3 -B -m unittest discover -s tests/benchmark -p '*_test.py'`).
Documentation diff/whitespace and numeric tables were checked. Full runtime CI,
new feature tests, OpenSpec proposal validation and independent budget review
were **not run or claimed** by this collection session.

## Exact remaining gate / handoff

CI performance diagnosis: the existing measurements now run successfully on
hosted allocations, but **INSUFFICIENT EVIDENCE for numeric-budget calibration**.
Budget exploration remains **BLOCKED**, not pending routine owner approval:

1. The label produced AMD/gen2 **n=2** and Intel/gen1 **n=1**, not three compatible
   allocations. Do not extrapolate one hardware cohort to the other or turn the
   six first/repeat commands into six independent replicas.
2. Before further calibration, the coordinator must resolve how to freeze or
   capture actual service identities, precise hardware/toolchain and provider
   cache conditions, then characterize each supported comparison population.
   This report does not authorize changes to the existing workflow/resources or
   further dispatches; any capture change follows the normal issue/OpenSpec gates.
   Missing metadata is a technical evidence gap, not permission to infer equality.
3. The pool choice (one guaranteed hardware cohort versus separate references)
   must be grounded in provider capability and cost constraints. If additional
   resources/paid usage are necessary, stop and obtain the owner's explicit
   cost decision; the existing three-run allowance cannot be extended silently.
4. Only after comparable evidence is adequate may a separate reviewed proposal
   derive a metric/variability policy and numeric limit. No threshold/multiplier,
   runtime guard, failure-policy change or automatic issue closure is delivered.

## Evidence and preservation

Private local evidence root: `/tmp/opencode/issue1-hosted-baseline-evidence`.
It contains a pre-dispatch ledger for each attempt, metadata, job/step UTCs,
private logs, downloaded artifacts and file/ZIP checksums. It is temporary local
storage, not a durable cross-machine URL. Raw private application diagnostics
and account screenshots are not published here. Shared references are the run
and artifact links plus this sanitized versioned report and issue records.

GitHub artifacts use the existing 30-day retention. A matching downloaded ZIP
SHA-256/API digest establishes integrity, not authenticity or comparability.
No budget threshold, runtime guard, PR, issue closure, merge or billing/settings
change is authorized by this report. The issue checkout remains retained for
the unfinished budget work.
