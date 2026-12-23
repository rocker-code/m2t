# Native test configuration: evidence

## A1–A3 protocol and initial baseline

Linux, Python 3.14.8, disposable Git repositories under `/tmp/opencode`, `src`
layout from the synthetic live fixtures, PHPUnit 10 lock, no installed vendor.
Run from the candidate repository:

```sh
base=$(mktemp -d /tmp/opencode/native.XXXXXXXX)
git archive 20684fa | tar -x -C "$base"
measure=openspec/changes/archive/2026-12-20-use-native-magento-test-config/measure.py
python3 -B "$measure" "$base"
python3 -B "$measure" "$base" "$PWD"
```

The first invocation captures the original flow; the second alternates order
each pair. Six samples per layout and revision, median [min, max] wall ms,
including process startup. Each selection runs `python3 -IB
skills/m2t-integration-tests/scripts/lib/project.py select "$checkout" "$suite" ''`
in the measured revision. Five `git --literal-pathspecs ls-files --error-unmatch`
calls for GraphQL are timed separately. Public admission uses a Docker stub
that records invocation and exits 99. Only live tests establish execution.

Initial `20684fa` observations before implementation:

| Step | Unit sources only | All suite sources |
|---|---:|---:|
| A1 blocked `unit BatchPassTest.php` | 40.80 [36.36,87.54] | 36.28 [35.02,43.71] |
| Authorized `init --json` | 33.58 [32.85,46.49] | 35.51 [31.20,38.99] |
| First unit selection | 20.20 [18.16,21.26] | 21.46 [18.34,23.39] |
| Init + selection per sample | 53.68 [51.38,67.76] | 58.27 [49.55,61.16] |
| A2 unit repeat | 21.26 [19.29,24.81] | 19.64 [18.66,24.27] |
| Integration first / repeat | — | 20.50 [18.23,26.12] / 21.39 [19.18,26.10] |
| A3 GraphQL first / repeat | — | 21.17 [19.21,22.98] / 20.28 [19.12,22.10] |
| GraphQL Git first / repeat | — | 3.57 [2.86,4.96] / 3.78 [3.52,4.21] |

Without write permission the agent stops at `project_not_initialized` (78);
no changes to files or staged entries. With permission, one init created
3 or 7 files to review for versioning, respectively. A second init after an
XML edit created zero, preserving hashes, modes, mtimes and template. A linked
worktree at the reviewed commit selected the same files, then selected its
own `local.xml` after a settings edit without affecting the original.

With no dump, init succeeded and reported `db/dump.sql` missing. `unit` and
`test` with `BatchPassTest.php` reached Docker. `graphql EndpointTest.php`
stopped before Docker (78) for missing data, then for an untracked synthetic
dump. Staging the compatible fixture in the disposable repository allowed
GraphQL to reach Docker. Fixture supply and permission to track files are
separate from authorization to initialize.

## Execution protocol

Baseline `20684fa8caebadb92699f33149c0168d684c6b3f`, candidate based on the
same revision with `project.py` blob `4611cd2` and `m2t-graphql` blob `2490f2f`.
The packaged CLI and local PHP 8.4 runner came from the same tree in each run.
The live scripts use stubbed installer transport, isolated state, synthetic
Magento bootstrap and HTTP code, real PHPUnit, Docker and application services.
Use a distinct local image tag in each tree:

```sh
export M2T_TEST_RUNNER_IMAGE=m2t-runner:native-candidate
export M2T_TEST_SEARCH_DIGEST=ghcr.io/rocker-code/m2t-opensearch@sha256:9593eebea1cb7c7965d82f8c7e3a13f342f2eaf4c70fc7108283280fbe615cc5
docker build -q -f runner/Dockerfile -t "$M2T_TEST_RUNNER_IMAGE" .
python3 -B tests/live/project_initialization.py
python3 -B tests/live/project_graphql.py
python3 -B tests/live/project_isolation.py
```

To include the wall and phase observations, run the following in place of
the first two Python commands above. The elapsed interval excludes fixture
construction, installation of the CLI, verification and teardown.

```sh
python3 -B - <<'PY'
from pathlib import Path
import subprocess, sys, time
sys.path.insert(0, "tests/live")
import project_initialization, project_graphql
run = subprocess.run
def timed(args, *a, **kw):
    if len(args) < 4 or args[1] != "--worktree" or args[3] not in ("unit", "test", "graphql"):
        return run(args, *a, **kw)
    path = Path(kw["cwd"]) / "measure.tsv"
    phases = args[3] != "unit" and "--manifest" not in args
    if phases:
        args = [*args[:4], "--timings", path, *args[4:]]
    start = time.monotonic()
    result = run(args, *a, **kw)
    print(args[3], args[-1], round(time.monotonic() - start, 3), result.returncode)
    if phases and path.exists():
        print(path.read_text())
    return result
subprocess.run = timed
project_initialization.main()
project_graphql.main()
PY
```

Each script checks
`src`, `.`, then `shop/web` with one test per direct invocation, without a
filter. Each group selects one of two passing classes. Cold means a new
application environment; shared services, images and dependency downloads
can be warm. Phase durations overlap with wall time; no absolute command-to-
PHPUnit start timestamp is recorded. No inferred start times or performance
estimates are used.

Baseline public command seconds (one observation per layout, in layout order):

| Command | Cold / first | Warm / resume |
|---|---|---|
| `unit BatchPassTest.php` | 8.156, 5.038, 10.503 | 2.539, 2.487, 2.754 |
| `test BatchPassTest.php` | 46.164, 39.656, 38.200 | 22.974, 21.999, 24.795 |
| `test --manifest` | 61.492, 52.041, 51.241 | 2.669, 3.449, 2.707 |
| `graphql EndpointTest.php` | 41.372, 31.798, 32.985 | 16.326, 16.703, 17.001 |

For `src`, integration cold/warm `runner_wall` was 15.007/11.931 s,
`application_phases` 0.196/0.136 s and `phpunit` 0.181/0.120 s. GraphQL
`vendor` took 6.406/1.980 s and `phpunit_process` 0.104/0.197 s. All direct
and grouped runs passed, with no extra attempts on resume.

## Regression checks

The candidate was built locally with `runner/Dockerfile` (image ID
`5b35fdf89e96`) and `tests/Dockerfile` using `--build-arg
RUNNER_IMAGE=m2t-runner:native-candidate` (image ID `2f9f644bc97d`).
The CLI was mounted read-only from the candidate checkout.

- `docker run --rm -v "$PWD":/code:ro m2t-test:native-candidate bats tests/runner tests/cli`:
  472 passed with no skips. The vendor preflight from `tests/run.sh` passed too.
- `bash tests/live/live-progress.sh m2t-runner:native-candidate`: real PHPUnit
  progress, reports and missing-payload handling passed.
- `python3 -B -m unittest discover -s tests/installer -p '*_test.py'`:
  61 passed, including installer, guidance, image publication and workflow checks.
- `python3 -B -m unittest discover -s tests/benchmark -p '*_test.py'`:
  18 passed. Both stock and custom paths kept instrumentation inside the
  disposable clone. The versioned budget and measurement policy are unchanged.
- ShellCheck with the workflow flags, installer syntax under `sh` and `dash`,
  runner image smoke, benchmark PHP syntax, Compose rendering, OpenSearch
  Minimum smoke and deliberate checksum rejection passed.
- `bash tests/live/graphql-sync.sh m2t-runner:native-candidate` passed.
  Edits after selection failed synchronization with 78, and reselection
  brought the changed source into the isolated snapshot.
- Active checkout searches for `phpunit-m2t` and `install-config-m2t` found
  only explicit decoys in negative tests outside historical material and specs.

## Candidate live checks

`project_initialization.py` passed all three layouts, including first and
repeated unit and integration execution without the GraphQL template or dump,
two passing groups, unchanged resume evidence and unchanged checkout snapshots
and Git status. Candidate public command seconds in the same layout order:

| Command | Cold / first | Warm / resume |
|---|---|---|
| `unit BatchPassTest.php` | 8.774, 5.187, 4.932 | 4.185, 2.810, 2.460 |
| `test BatchPassTest.php` | 49.237, 37.678, 31.779 | 35.740, 21.427, 21.500 |
| `test --manifest` | 91.033, 52.699, 48.444 | 3.166, 2.549, 2.455 |

The large warm integration time in `src` was concentrated in `runner_wall`;
the other two warm runs took 12.007 and 11.925 s in that phase. Neither the
wall-time increase nor the slower first group run repeated across layouts.

`project_graphql.py`: 9 passes across `src`, `.` and `shop/web`. Cold,
warm and XML-only selection changes all reached the private endpoint and
verified the fixed synthetic key, private installation path, source integrity,
host and runner log names, `selection.config` and no published HTTP port.
Public command seconds in layout order: cold 43.846, 35.320, 40.745;
warm 17.711, 23.856, 15.826; custom 17.618, 19.339, 14.918. No warm or
custom selection imported the dump.

`project_isolation.py` passed with concurrent linked Git worktrees. The two
jobs reached separate HTTP and database instances. The shared network had
neither private DNS nor an accessible HTTP socket. The interrupted job
recovered, its peer kept its HTTP instance and completed, and the E2E
database sentinel and state remained unchanged. Source snapshots matched.

In `src`, integration cold/warm `runner_wall` was 15.595/24.242 s,
`application_phases` 0.218/0.179 s and `phpunit` 0.212/0.332 s.
GraphQL cold/warm/custom `preparation` was 1.947/0.798/0.874 s,
`http_readiness` 4.133/3.790/3.869 s and `phpunit_process`
0.104/0.061/0.110 s. Only the first run had a `source_dump` phase (0.446 s).

### Timing controls

The first candidate runs overlapped with other Docker and Bats jobs. The
original baseline exercised `<phpunit/>`, while the new fixture includes
Magento's URL placeholder and checks the effective key and installation.
Cold GraphQL wall times increased in all three layouts in this first pass.
Service setup took 21.537–27.595 s of the candidate cold runs; the effective
PHPUnit process took 0.104–0.116 s. These observations alone cannot isolate
the effect of changing source selection.

For the follow-up, from the candidate directory, with `base` and
`M2T_TEST_SEARCH_DIGEST` as above, use the same `src` application, XML,
endpoint test and recovery sequence for both installed packages:

```sh
control=openspec/changes/archive/2026-12-20-use-native-magento-test-config/measure_graphql.py
M2T_TEST_RUNNER_IMAGE=m2t-runner:native-baseline-20684fa python3 -B "$control" "$base"
M2T_TEST_RUNNER_IMAGE=m2t-runner:native-candidate python3 -B "$control" "$PWD"
```

A preliminary paired host run under parallel test load showed an increase
in median full `init` wall time from 36.61 to 40.52 ms. To separate init work
from process startup, I loaded each revision's `project.py` once using
`runpy.run_path` and timed `initialize(str(checkout), {}, result)` with fresh
fixtures and empty `created`, `preserved` and `capabilities` containers.
Across 30 alternating pairs, unit-only medians were 1.049 [0.977,3.346] vs
0.916 [0.847,1.319] ms and full medians were 1.603 [1.473,2.326] vs
1.137 [1.074,1.661] ms. This diagnostic excludes shell and interpreter
startup and JSON output.

### Matched GraphQL follow-up

With other suites finished, both installed CLIs returned 78 before Docker
for the missing dump and again for the untracked dump. Both then passed the
same test on cold and warm runs after the fixture was tracked. One pair,
seconds, same `src` layout and placeholder, fresh state per revision:

| Observation | Baseline cold / warm | Candidate cold / warm |
|---|---:|---:|
| Public wall | 34.696 / 14.703 | 34.260 / 16.021 |
| Vendor | 6.100 / 1.700 | 5.828 / 2.032 |
| Services | 20.874 / 6.030 | 20.688 / 6.876 |
| Snapshot | 0.578 / 0.594 | 0.550 / 0.576 |
| Preparation | 1.437 / 0.731 | 1.414 / 0.758 |
| HTTP readiness | 3.804 / 3.762 | 3.794 / 3.810 |
| PHPUnit process | 0.050 / 0.050 | 0.064 / 0.094 |

The cold increase did not repeat. The warm candidate took 1.318 s longer,
with larger differences in services (+0.846 s) and vendor (+0.332 s) than
in preparation (+0.027 s). Neither warm invocation imported the dump.
These individual runtime observations do not establish a speedup or a
repeatable runtime regression.

## A1–A3 paired host comparison

Six alternating pairs after the other suites completed. Same commands,
scenarios and units as the initial baseline; each row gives median [min, max]
in milliseconds. Combined time is calculated within each sample before
taking the median. Public admission times include the failing Docker stub.

| Observation | `20684fa` | Candidate |
|---|---:|---:|
| A1 unit-only blocked | 35.62 [34.62,41.17] | 36.18 [33.86,38.23] |
| Unit-only init | 31.84 [30.55,35.04] | 31.20 [30.03,32.57] |
| Unit-only first selection | 18.44 [16.59,21.25] | 18.33 [17.39,19.28] |
| Unit-only combined | 51.13 [47.15,53.83] | 49.63 [48.40,51.52] |
| Full blocked | 32.92 [32.06,34.20] | 33.33 [31.67,35.99] |
| Full init | 31.65 [30.75,32.41] | 29.92 [29.41,31.96] |
| Full first unit selection | 19.11 [17.97,21.67] | 18.11 [16.66,18.32] |
| Full combined | 50.76 [50.20,52.42] | 47.92 [46.38,50.28] |
| A2 unit-only repeat selection | 18.83 [17.40,19.20] | 18.11 [17.68,19.78] |
| Full repeat init after edit | 32.10 [30.82,33.85] | 31.70 [30.42,33.43] |
| Full unit repeat selection | 18.54 [17.24,19.73] | 18.64 [17.41,20.05] |
| Linked worktree | 17.90 [17.02,19.72] | 18.05 [16.64,19.09] |
| Linked worktree with local XML | 18.07 [16.93,19.48] | 18.63 [17.64,19.60] |
| Integration first | 19.04 [17.84,19.54] | 18.45 [17.89,19.71] |
| Integration repeat | 18.37 [17.70,19.37] | 18.91 [17.29,20.06] |
| A3 unit admission without dump | 126.82 [124.05,143.27] | 127.11 [124.68,128.96] |
| Integration admission without dump | 252.73 [247.38,273.44] | 252.26 [250.82,253.46] |
| GraphQL missing dump | 34.16 [32.36,35.36] | 35.16 [34.34,36.70] |
| GraphQL untracked dump | 49.66 [46.75,52.63] | 48.30 [47.44,50.36] |
| GraphQL first | 17.97 [17.03,19.29] | 18.71 [18.17,19.37] |
| Five Git checks first | 3.54 [3.33,3.84] | 3.83 [3.50,4.27] |
| GraphQL repeat | 17.97 [17.46,19.05] | 18.57 [17.52,20.11] |
| Five Git checks repeat | 3.33 [2.89,4.73] | 3.78 [3.27,3.96] |
| GraphQL admission with tracked dump | 274.60 [271.39,299.98] | 270.71 [268.11,273.73] |

A second six-pair run gave full combined medians of 50.49 vs 49.41 ms.
Warm integration differed by 0.06 ms; warm GraphQL was again slightly
higher (17.87 vs 18.54 ms). To isolate repeated GraphQL selection, I ran
60 alternating pairs of the same `select` command on two fixed, initialized
`functional` fixtures, without Git or Docker. Medians were 18.656
[17.392,20.634] vs 18.540 [17.279,20.092] ms. With the modules loaded once
and stdout captured in memory, the same 60 pairs of `main("select", path,
"graphql", "")` measured 0.418 [0.400,0.901] vs 0.405 [0.392,0.511] ms.
The small difference did not persist in this larger check.

### Interventions and scope

- A1: both flows require permission and one explicit init. With no permission,
  both stopped at 78 with unchanged files and index entries. Newly generated
  files reviewed and versioned in the disposable repos fell from **3 to 2**
  for unit only and **7 to 2** for all suites. The candidate adds only the
  settings and key-bearing template. Native sources were already staged.
- A2: both repeat inits created zero files and preserved the edited XML, modes
  and key. Repeated selections needed no init. A local settings change in
  the linked worktree selected `local.xml` there only.
- A3: both flows still require obtaining compatible synthetic data and
  authorization to track it. The five GraphQL inputs remain mandatory. No
  extra file under `dev/tests` needs review or synchronization with upstream.

All measurements use disposable synthetic fixtures. No external consumer
checkout, production data, paid CI benchmark or release was used. Actual
consumer performance remains unverified.
