# Magento compatibility

## Read the public report

The [results table](https://m2t.run/#compatibility) and README image share
one snapshot. The date is the UTC start date of the **main push run**. Open
the run to check its SHA and attempts. Expand the table's runtime details
for the versions observed in each selection. These representative tests
cover only the listed selections. [Profile coverage](../../skills/m2t-integration-tests/compatibility.md)
and validation of an installed release are separate.

| State | Meaning at refresh |
| --- | --- |
| Passed | A successful job and verified v1 result agree on the selection, runtime and exact case/assertion counts below. |
| Stale | A verified pass reached seven days (168 hours) since that cell's UTC result timestamp. Retrying another job does not reset its age. |
| Failed | The job failed and its result verifies an assertion failure. |
| Error | Setup, execution or cleanup failed with zero reported counts. Unobserved versions are omitted. |
| Running / Cancelled | The authoritative job is queued or active, or was cancelled. No result upload is required. |
| Unavailable | No trusted result: for example, skipped, missing, expired, conflicting, malformed or unknown evidence. |

Pages checks the latest upstream `runner-image.yml` push on `main` against
the current checkout and rechecks the identity after collection. A failing
aggregate can still have verified peers. A changed attempt invalidates the
snapshot; a rebuilt producer invalidates older results. There is no fallback
to an earlier run. Failures and cancellations keep their labels as they age;
invalid or expired evidence cannot establish even a stale pass.

Pages builds on main pushes and on an hourly schedule. The first build may
precede the tests. Results and age labels change only on a successful
publication. Image caches can lag; compare the run ID with the linked table
and [workflow](https://github.com/rocker-code/m2t/actions/workflows/runner-image.yml).

## Prepare a local reproduction

Use a disposable Linux amd64 Docker daemon, a clean candidate checkout
and Python 3.11 or later. Keep the temporary directory on the same path
on the Docker host. Never use a shared daemon or a release environment.

```bash
set -eu
export MATRIX_SHA=$(git rev-parse HEAD)
export GITHUB_RUN_ID=1 GITHUB_RUN_ATTEMPT=1 BUILD_ATTEMPT=1 GITHUB_EVENT_NAME=local
work=$(mktemp -d)
export MATRIX_EXPORT=$work/images
bash tests/image-variants.sh --ci
export CATALOG=$(sha256sum "$MATRIX_EXPORT/catalog.json" | cut -d' ' -f1)
```

The validation producer checks immutable upstream manifests and builds
php83, php84, php85 and opensearch3 once using the CLI source labels.
It retains the contribution aliases, image smokes and checksum negatives.
Each selected tar is bound to the producer's catalog digest, run, build
attempt, platform, source inputs and Docker ID. Hosted transfers expire
after one day; repeat the complete build and matrix after expiry.
Protected publication uses its own build and never imports these images.

## Reproduce a cell

Continue on a **fresh disposable daemon** with the same checkout and
transfer directory. Supply no personal credentials. For example:

```bash
python3 -B tests/live/matrix_cell.py "$work/cell" "$MATRIX_EXPORT" 2.4.9 unit
```

Replace the line and suite with any row and column below. Each invocation
requires a new work directory, run/attempt identity and dedicated daemon.
The job fetches the public store anonymously, writes a private empty Composer
auth object, verifies the input checksums and runs the candidate's `init --json`.
It checks the loaded IDs before and after initialization. The CLI checks the
mounted inputs, installed packages against the lock, PHP, Composer, PHPUnit
and selected services before the native case. A missing prerequisite fails
the job. No stable installation or secret fallback is supported.

| Line | Patch | Unit | Integration | GraphQL | Static | REST | SOAP | Functional |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2.4.7 | 2.4.7-p10 | PHP 8.3 | PHP 8.3 | PHP 8.3 | PHP 8.3 | PHP 8.3 | PHP 8.3 | PHP 8.3 |
| 2.4.8 | 2.4.8-p5 | PHP 8.4 | PHP 8.4 | PHP 8.4 | PHP 8.4 | PHP 8.4 | PHP 8.4 | PHP 8.4 |
| 2.4.9 | 2.4.9 | PHP 8.5 | PHP 8.5 | PHP 8.5 | PHP 8.5 | PHP 8.5 | PHP 8.5 | PHP 8.5 |

Policy revision 2 selects the same profile for a plain base and its valid
`-pN` patches. Each cell still requires the exact fixture version above.
For example, `2.4.8-p4` selects `m248`, but the `2.4.8-p5` result applies
only to `2.4.8-p5`.

The 21 checks use suite IDs `unit`, `integration`, `graphql`, `static`, `rest`, `soap` and `functional`. See [native
selections](../../skills/m2t-integration-tests/compatibility.md#reproduce-a-native-selection)
for exact paths, filters and locked Static dependencies. Expected cases/assertions
are 1/2, 3/3, 1/39, 1/1, 1/6, 1/4 and 1/1 respectively. GraphQL also checks the seeded SKU `24-MB01`.
REST selects `GroupRepositoryTest::testCreateGroupDuplicateGroupRest` with
only `Magento_Customer::group`. The native duplicate submission must return
HTTP 400 and JSON `message` equal to `Customer Group already exists.` The job
checks the private receipt, both reports and disposal of its unique store.
To exercise failure locally, append `--fail-rest` to a fresh `rest` cell with
`GITHUB_EVENT_NAME=local`. Expect exit 1 and a failed cell. The control restores
the edited expectation; verify the fixture and retry with fresh state.

SOAP selects `GroupRepositoryTest::testCreateGroupSoap` with the same group
leaf in a separate store. Every job verifies a 401 for an unrelated protected
service, the WSDL digest, `customerGroupRepositoryV1Save`, both reports and
owned disposal. To test WSDL failure, use a separate initialized, detached
fixture copy with only the selection edit. From the candidate checkout run
`python3 -B tests/live/native-suites.py "$root" soap "$reports/broken.xml" --fail-soap`.
Expect a nonzero WSDL refusal and no report. Verify restoration and rerun
without `--fail-soap` with a fresh report path. The control is local only.

For Functional, use suite `functional` in the cell command above. The job
generates `M2tStorefrontProductTest` and verifies a guest search for Joust,
a browser click on Joust Duffle Bag and visible SKU `24-MB01` on the product
page. It checks both reports, the native steps, the browser session and
owned disposal. Append `--fail-functional` locally on a fresh cell to
verify a wrong SKU (exit 1). The control creates and removes a separate XML
in the disposable copy. A readiness timeout returns 69 without a test verdict.
Rerun with fresh state after checking cleanup.

Static checks `StoreDimensionProvider.php` with only `testStrictTypes` in
`PHP Coding Standard Verification`. Like Unit it starts no application
services. The job verifies the private file and XML digests against the
fixture and the receipt against fresh JUnit. Only v1 results are uploaded.
The installed release check separately exercises the PHP 8.4 pair.

After interruption, repeat the same command with `--cleanup` to finish
the owned selection's preview and confirmed teardown. Preserve uncertain
resources for diagnosis. Retire the disposable daemon and its private
directory after use. Never share its volumes with another job.

## Required checks and retries

On trusted upstream PR heads, main pushes, version tags and manual
dispatches, expect `Magento <line> — <label> Tests` for each combination
in the table, for example `Magento 2.4.9 — GraphQL Tests`. Keep `test`
required. After verifying the checks on the repository, require
`Magento compatibility` from GitHub Actions on main, with up-to-date
branches and reviewed workflow changes. Enable read-only contents,
Actions read for reconciliation and hosted Linux amd64 runners. Preserve
protected release environments and their independent approvals.

Forks retain contribution checks. For fork validation, review the exact
commit and workflow against trusted base policy first. An authorized
maintainer can transfer that immutable SHA to an approved upstream
validation branch, verify its SHA again, then open an upstream PR for
the same commit. Verify check association with the reviewed head before
merging; never substitute a manual run for a main push. A missing or
skipped result cannot establish compatibility.

Use **Run workflow** on `runner-image.yml` to reproduce the matrix.
The opt-in recovery exercise is restricted to the issue branch on its
first dispatch attempt. It changes one disposable unit assertion, restores
the source, and requires the resulting failed check and blocked gate.
Use `gh run rerun <run-id> --job <numeric-job-id>` on a failed native
check to rerun it and its dependents. For a changed SHA, rebuilt producer,
expired image or changed fixture, repeat the entire validation. Existing
protected release retry restrictions still apply.

## Reading v1 results

With contents and Actions read, select one upstream `runner-image.yml`
push on `main`. Verify repository, event, workflow, SHA and latest attempt
through the Actions API. On a clean checkout at that SHA with hosted file
modes (`umask 022` before checkout; mode bits enter the runner input digest), use
`tests/live/matrix_gate.py` as the reference reader. List all attempt jobs
and run artifacts, rejecting truncated inventories. For each exact job
name use its latest scheduled occurrence, even if cancelled. A partial
retry may copy a completed success under a new job ID. Retain the original
attempt only when both successes have identical start and finish times
and runner ID, and execution ended before the copied job was created.
Verify the latest successful `test` producer, its unique
`matrix-<runId>-<buildAttempt>-catalog/catalog.json` and SHA-256. Require
the same build attempt and catalog digest for all results. Verify artifact
origin, creation time within the job, digest, size and expiry. Catalog
and result retention is 90 days. Never display arbitrary artifact text.

Each `magento-v1-<runId>-<attempt>-<line>-<suite>/result.json` has the
following exact fields (illustrative identities):

```json
{"schema":1,"sha":"1111111111111111111111111111111111111111","fixture":"0216215efa40e9216d97b117c570850beca24b7b","runId":123,"attempt":2,"buildAttempt":1,"catalog":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","line":"2.4.9","magento":"2.4.9","suite":"unit","status":"passed","executed":1,"assertions":2,"timestamp":"2026-12-30T03:00:00Z","runtime":{"profile":"m249","php":"8.5.14","composer":"2.10.3","phpunit":"12.5.14","images":{"runner":"sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"},"services":{}},"runUrl":"https://github.com/rocker-code/m2t/actions/runs/123"}
```

Runtime image IDs cover runner plus DB (`db`), `search`, `amqp` for
Integration, GraphQL, REST, SOAP and Functional, plus `cache` for GraphQL, REST,
SOAP and Functional. Only Functional adds `runtime.functional`, containing
`test`, `mftf`, `codeception`, `webdriverModule`, `phpWebdriver`, `browserDigest`,
`imageId`, `browserVersion` and `driverVersion`. All are required strings
matching the pinned selection. `services` contains
the observed versions for the same non-runner roles. `passed` requires
the successful authoritative job and complete expected execution.
`failed` means a verified assertion failure (for example the unit exercise
has 1 execution and 1 assertion); `error` covers setup or unproved outcomes
with zero counts, and null Magento/runtime when unobserved. Use positive
integer IDs, nonnegative integer counts, UTC completion time and the
canonical upstream link. Derive `running` and `cancelled` from the job.
Missing, conflicting, expired or invalid evidence yields `unavailable`
even if an earlier attempt passed. Never combine runs.
