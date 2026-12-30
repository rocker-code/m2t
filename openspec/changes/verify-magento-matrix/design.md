## Context

At `6bb95c4b2dbf960c5f43fc610020e407a33bdbb8`, #121/#250 supplies verified native selections. Its local evidence at `864d783706fa52e3462be766c17d0132f8ed7e95` covers 15 cases and 132 assertions. Hosted evidence is pending. `runner-image.yml:test` builds validation images via `tests/image-variants.sh --ci`; its tags and labels differ from `project_images.source`. `scripts/release-images.py` separately stages protected OCI layouts with provenance, encrypted transfers and immutable retry rules. Reusing either a stable installation or an arbitrary local tag would lose candidate identity.

## Goals / Non-Goals

Freeze the validation producer and public reader contract for #122 before implementing #123. Preserve `magento-compatibility`, `project-initialization`, `global-distribution`, contribution security and the #99 checks. No edition split, placeholder cells, changes to product defaults, release secrets, publication or site changes.

## Decisions

### One validation producer, nine independent consumers

Use the existing validation build in `runner-image.yml` for trusted same-repository PRs (explicit PR head SHA), upstream main pushes, release candidates and trusted manual runs (resolved commit). Check detached HEAD against trusted event metadata; keep PR merge-ref checks and tested head identities distinct. Preserve existing contribution tests for forks. Treat untrusted code as ineligible for privileged execution; no `pull_request_target` execution. Require trusted base policy review for workflow changes. For a fork, review the exact head, transfer that immutable commit to an approved upstream validation ref and validate it there; verify the SHA again and document required-check association. Never grant release authority to dispatch or accept a manual result as main.

Use `scripts/package_release.py`'s validated plan with `skills/m2t-integration-tests/scripts/lib/project_images.py:source` for labels, source inputs and refs. Build php83/84/85 and opensearch3 once each per validation build; preserve image smokes, checksum negative, aliases, `VALIDATED_RUNNER`, upstream manifest checks and existing local use. Export each owned variant separately with short retention, alongside a bounded catalog keyed by variant containing SHA, linux/amd64, source inputs, labels, image ID and archive SHA-256; retain immutable upstream refs from `scripts/distribution.py`. Anchor catalog digest and producer attempt in successful producer outputs. Bind to run and SHA; reject missing, extra, duplicate or mismatched entries, unsafe archives, unexpected image tags, substituted IDs or failed verification before use. Transfer only selected owned variants; inspect loaded images against source requirements and recorded IDs before and after init. Never fall back to a rebuild, stable tag or override. Keep the protected release build as its own context per `global-distribution`; never import validation archives into privileged jobs.

### Fixture and runtime freeze

Use public `rocker-code/m2t-magento-fixture@0216215efa40e9216d97b117c570850beca24b7b` (#1, merged PR #3). Fetch anonymously, check clean detached HEAD, verify tracked sources and selected `db/magento-<line>/SHA256SUMS` from root. Derive only `magento_root`, `graphql.dump` and `graphql.env_template` together from committed v1 config per pinned README. Compare full config and all paths even for identical template bytes. Preserve selectors, manifest, upstream lock and sample data. Stop on other changes. Keep Git metadata private and inputs readable by the non-root runner as in `scripts/smoke-released-search.sh`.

| Line | Expected patch/profile | PHP / PHPUnit seen by #121 | DB / cache seen by #121 |
| --- | --- | --- | --- |
| 2.4.7 | 2.4.7-p10 / m247 | 8.3.38 / 9.6.15 | 11.8.10 / 8.1.13 |
| 2.4.8 | 2.4.8-p5 / m248 | 8.4.29 / 10.5.45 | 11.8.10 / 8.1.13 |
| 2.4.9 | 2.4.9 / m249 | 8.5.14 / 12.5.14 | 12.3.4 / 9.2.2 |

Assert exact patch, profile schema/revision 1/1, compatible image identities and actual locked tools. #121 also observed Composer 2.10.3, search 3.10.0 and AMQP 4.3.9. Use fresh observations under existing runtime checks; never copy historical IDs or override detection. Run candidate `bin/m2t --worktree <root> init --json` unchanged. `project.py:prospective_suites` prepares the selected profile's configured capabilities, so allow only that profile's required images during init; verify zero builds and inspect identities separately from counts. Execution uses only suite roles. Unit starts no services; Integration installs an independent schema with DB/search/AMQP; GraphQL adds cache, matching import, indexing and isolated HTTP. Confirm the seeded SKU `24-MB01` against the intended store in addition to the native case.

Reuse `tests/live/native-suites.py` CASES, exact paths, namespaces, filters, candidate `--cli`, `--junit` and GraphQL-only `--sandbox-id`. Require fresh regular XML, matching successful process, completed execution and exact leaf cases/assertions across all three generations:

| ID / command | Native selection | Proof |
| --- | --- | --- |
| unit / unit | StoreTest::testSetWebsite | 1/2, website 2 |
| integration / test | StoreTest::testLoad | 3/3, datasets #0–2: 1 → 1, default → 1, nostore → null |
| graphql / graphql | ProductSearchTest::testFilterProductsByDropDownCustomAttribute | 1/39, three products, filters and aggregations |

Reject contradictory totals, stale destinations and skipped or erroneous leaves. Preserve actual CLI exit through reporting and teardown. Existing `--fail-unit` verifies an expected failure and returns success: expose the underlying failure to the matrix in a controlled validation-only exercise, restore the disposable input and exclude injected evidence from compatibility. Never enable injection on release or main.

### Trust, isolation and recovery

Pin actions, use contents read with checkout credentials disabled, grant Actions read only where needed. Never persist tokens or pass them to test code. Use private per-run/job/attempt HOME, state, fixture Git root, sandbox, report and Docker resources. Start with job-owned mode 0600 `$HOME/.composer/auth.json` containing `{}` for public dependencies. Test anonymous install before fan-out; if unavailable, fail closed and report the prerequisite. No automatic secret fallback, shared mutable cache, raw logs, fixtures or credentials in artifacts. Limit job wall time, report size and concurrent jobs (at most nine); preserve native outcome on timeout, cancellation and cleanup error. Trap exits plus always-run scoped dry-run/confirmed `down` for the exact owned selection, including GraphQL token. Fail on cleanup error after success, preserve uncertain resources for diagnosis and rely on disposable runner retirement after hard cancellation.

### Gate and partial attempts

`Magento compatibility` always evaluates producer, expected Cartesian set and job conclusions including skipped prerequisites. Require both successful authoritative jobs and matching evidence. Add this dependency before protected preflight and enforce through publish, completion and promotion, including retry paths. Preserve `scripts/release_gate.py` original protected tag creation, live target, environments, permissions, queue, encrypted evidence and successful build retry restrictions. Installed `prove-consumer` retains the distinct PHP 8.4 pair, receipt and public readback.

Read complete attempt job inventories for the same upstream workflow/run through the current attempt. For each exact check name select its latest scheduled occurrence, including cancelled or skipped jobs. Require one matching artifact from that attempt for success; reject duplicate jobs or records, expired inputs, partial pagination, future attempts or ambiguous provenance. An untouched earlier success counts only with identical run, event, tested SHA, fixture, schema, matrix and producer attempt/catalog digest. Rebuilding invalidates all dependent cells. Retry the failed job and dependent gate; rerun the full validation on changed inputs. Never bypass protected retry restrictions. A cancelled gate or missing run blocks promotion even when no summary can be emitted.

### #123 reader contract (v1)

Publish one allowlisted JSON record per job as `magento-v1-<runId>-<attempt>-<line>-<suite>/result.json` and a bounded check summary. Example with illustrative identities:

```json
{"schema":1,"sha":"1111111111111111111111111111111111111111","fixture":"0216215efa40e9216d97b117c570850beca24b7b","runId":123,"attempt":2,"buildAttempt":1,"catalog":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa","line":"2.4.9","magento":"2.4.9","suite":"unit","status":"passed","executed":1,"assertions":2,"timestamp":"2026-12-30T03:00:00Z","runtime":{"profile":"m249","php":"8.5.14","composer":"2.10.3","phpunit":"12.5.14","images":{"runner":"sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"},"services":{}},"runUrl":"https://github.com/rocker-code/m2t/actions/runs/123"}
```

Require exact keys, nonempty bounded strings, lowercase full Git and SHA-256 identities, positive integer IDs/attempts, UTC completion time and nonnegative integer counts (exclude booleans). Runtime contains only observed versions and content IDs by required role (`runner`, `db`, `search`, `amqp`, `cache` as applicable; services omit runner). `passed` requires complete proof above; `failed` denotes verified assertion failure; `error` covers setup, infrastructure or invalid execution (zero counts when unproved, null magento/runtime if unobserved). Use only public fixture identity. Reconstruct URLs from trusted metadata. No arbitrary markup or diagnostic strings.

Using contents/read and actions/read, select one upstream `runner-image.yml` push on `refs/heads/main`, verify metadata, SHA, attempts, artifact origin and catalog before displaying results. Apply the same reconciliation even when the gate failed. Derive `running` and `cancelled` from authoritative job state; absent, expired, invalid, unknown or inconsistent evidence yields `unavailable`. Never backfill from another run. Document retention, examples for failures and missing evidence, and publish the effective contract on #122 before #123 integration.

## Risks / Trade-offs

- Transfer cost and cold dependency downloads → measure build, upload/download/extraction, service readiness, app setup, CLI wall, leaf JUnit and teardown separately. Compare equivalent base/candidate runner, inputs and cache states by SHA/run/attempt. Record queue/DAG waits, elapsed time, runner-minutes, storage and resource pressure. Existing #121 local times are context only. Label limited samples provisional; prefer median and spread of three comparable existing runs. No extra paid repeats for benchmarking.
- Missing hosted proof or altered release guards → keep promotion closed. Review policy against trusted base and exercise negative paths before relying on required checks.

## Migration Plan

Document exact check names, required gate and trusted workflow settings, retention, local one-cell procedure, failed-job rerun and recovery. Verify real hosted outcomes before requiring the gate. Roll back through a reviewed revert with publication held until equivalent proof is restored. No release or repository settings mutation during validation.
