# Design

## Context

At `7490661c6c43588ef07ebaf62a90016242dbfc50`, `project.py` locks the project, validates inputs, plans two possible writes and publishes complete files. `compatibility.py` (#138) already resolves a selected root. The #139 schema 2 catalog binds nine IDs to revision 1 policy. The #140 installed reader validates the full catalog offline, but `image_catalog.acquire` only handles php84 and Minimum and groups failures together. `image.sh` builds PHP 8.4 by default. Blindly invoking either execution path would prepare incorrect variants.

## Goals / Non-Goals

**Goals:** Make one invocation's selection reproducible from reviewed inputs, verify local availability and allow another worktree to reuse completed work.

**Non-Goals:** No profile persistence, migration, new public flags, installation changes, sandbox creation, suite routing (#121), hosted store matrix (#122) or releases. Keep standalone exec and the existing php84/Minimum release proof intact.

## Decisions

1. **Use the selected application.** Under the existing project lock, call `compatibility.resolve_root(project, config["magento_root"])` after `init_selection`. Preserve `project.Problem` across script/import boundaries. Validate paths and write feasibility before acquisition. Derive prospective capabilities from the same `input_paths` as `findings`, subtracting only files in the validated write plan. Actual results reflect files on disk. Never replace an initialized missing key. Publish only after verification; retain existing interrupted publication recovery.
2. **Share selection and acquisition.** Expose a reusable operation taking the current root, selected application, requested suites and resolved package/source context, returning the #138 selection and verified role → reference/platform/local ID records plus counts. Init requests all prospective suites; #121 can request a subset after its own input checks. Always include the runner. `instance.sh` and `scripts/compose/{instance,graphql}.yaml` justify db/search/amqp for either persistent suite and cache only for GraphQL. Deduplicate by immutable reference and platform, enforcing all applicable checks. Recompute each invocation; a saved readiness flag would miss image removals and lock changes.
3. **Keep trust boundaries distinct.** Bind installed mode to the already resolved active version for the command. Read its checked matrix and complete `image_catalog` metadata once before Docker; never fall back to checkout, overrides or tags on error. Extend existing runner checks to each selected variant (source, version, revision, kind, variant and search binding); preserve Minimum recipe/tree/upstream checks. Verify exact pinned upstream service references from `scripts/distribution.py` without imposing M2T labels on third-party images. Require valid local ID, expected repository digest and linux/amd64. Keep catalog inventory and package mode lists synchronized.
4. **Source candidates.** Use reviewed checkout pins for upstream services and existing runner Dockerfile and Minimum recipe for selected local builds. Bind the candidate to source revision, effective build inputs including dirty changes, variant, platform and applicable recipe labels. Verify the resulting immutable ID and labels on build and reuse; return that ID for CI. Keep local build identity distinct from published digests. Avoid mutable default tags and release lookup. No test containers or project code during preparation.
5. **Serialize the check and acquisition.** After the project lock, use a private per-user image lock outside projects, held across reinspection, acquisition and verification; use a consistent order and release on exit. This trades parallel cold downloads for simple shared-cache safety. Only a confirmed miss allows a bounded quiet pull or build. Treat daemon errors, timeouts, malformed inspect data and conflicting identities as failures. Reinspect afterward. Never prune or undo verified images.
6. **Preserve v1.** Add nullable `runtime` only to output. `pulled`, `built` and `reused` are disjoint verified counts; `built` distinguishes source candidates from downloads. A resolved profile on failure describes attempted work only. Preserve existing syntax, path, configuration and #138 codes. Distinguish Docker unavailable, invalid catalog, pull, build, digest/identity mismatch and unexpected failures with stable codes and safe English guidance. Capture subprocess streams privately. Keep help Docker-free and show cache hits, singular/plural counts, file summaries and missing inputs in human mode.

Proposed `runtime` examples for #122, pending implementation proof:

| Result | Fragment | Meaning |
| --- | --- | --- |
| success, exit 0 | `{"runtime":{"magento":"2.4.8-p5","profile":"m248","pulled":1,"built":0,"reused":3}}` | Integration available, GraphQL dump absent |
| failure, exit 78 | `{"error_code":"unsupported_version","runtime":null}` | No selected profile |
| failure, nonzero | `{"error_code":"download_failed","runtime":{"magento":"2.4.9","profile":"m249","pulled":0,"built":0,"reused":1}}` | Verified progress only |

Record the effective schema, exit codes and **complete observed** public success and failure examples in the operator/usage documentation before downstream consumption.

## Risks / Trade-offs

Exact metadata and Docker access become prerequisites for successful init. Repair synthetic consumers that currently use empty manifests or reject all Docker calls; preserve negative tests and avoid a production bypass. Long downloads increase lock time. An unavailable registry must have no effect on a verified warm cache. Rollback leaves v1 files readable and shared images untouched.

### Test preflight and evidence

Policy baseline: repository `AGENTS.md`, `openspec/config.yaml` and workflows at the base above; installed `develop/references/{AI_WORKFLOW,WORKTREES,TEST_STRATEGY}.md` and native planning skills reviewed during planning. Recheck current policy before Apply. All evidence below is pending.

| ID / acceptance | Boundary and fixture assumption | Focused proof before broad gates |
| --- | --- | --- |
| A5 / 1,6 | `tests/cli/init.bats` currently forbids all Docker; `project.py` selects nested roots | Extend with exact supported manifests and a recording Docker double; ambiguous, unsafe, unsupported and conflicting inputs, help and bad options still cause zero acquisition or writes; parse clean JSON and stderr |
| A6 / 1,2,6 | `tests/installer/distribution_test.py::test_installed_init_and_update_require_resources` uses synthetic composer data; `tests/cli/init.bats` covers custom XML and file recovery | Exercise installed and checkout v1, custom paths, missing dump, pending template, unit-only and no suites; check exact role sets, preserved bytes, file modes, errors and human summaries |
| A1 / 2,3 | `tests/live/project_initialization.py` copies synthetic Composer inputs; existing tests lack real three-store image evidence | Add focused public init proof on each pinned store below with isolated empty Docker storage; observe exact pulls/builds, IDs, labels, counts and zero container starts; check candidate reuse and no unrelated variants |
| A2,A3 / 3,4,5 | `image_catalog.py`, `search_runtime.py` and installed package tests currently target php84/Minimum | Extend installed acquisition tests and real warm-cache proof: second independent checkout offline, switch m247→m248→m249, change lock/package and remove one disposable image; verify only differences, shared search, preserved files, standalone exec and installer regression |
| A4 / 3,4,6 | Current generic acquisition error obscures failed inspect versus miss | Inject unavailable daemon, interrupted download, wrong digest/platform/labels, tag-only, invalid catalog and unknown error via Docker double; assert selective retry, no publication or secrets, no pruning and bounded diagnostics |
| A7 / 4,5 | Existing same-project concurrent Bats test cannot prove cross-worktree sharing | Retain same-root case and overlap separate worktrees with shared recording store; assert independent profiles and files, serialized misses and lock recovery |
| Guidance / 6 | `tests/installer/agent_guidance_test.py`, `package_test.py`, `tests/live/project_graphql.py`, `graphql-detached.py`, `graphql-*.sh`, `dependency-store.py`, `db-sql.py` consume guidance, resources or init | Run focused guidance/package checks and affected live samples; audit synthetic locks, image assumptions and shared helpers before wider runs |

Delivered fixture: `rocker-code/m2t-magento-fixture#1` closed at `0216215efa40e9216d97b117c570850beca24b7b`. Its README selects `magento-2.4.7`, `magento-2.4.8`, `magento-2.4.9` in independent clones by replacing **all** default store occurrences in the tracked v1 document. Compare against that transformation and verify each `db/<store>/SHA256SUMS`, matching template, dump, source, suite files and untouched lock. Assert exact `2.4.7-p10/m247/php83`, `2.4.8-p5/m248/php84`, `2.4.9/m249/php85`; fixture restore PHP and database versions do not select images.

Before expensive runs verify test discovery, actual candidate checkout/package, tool versions, fixture access and paths, platform, daemon isolation and ownership of disposable clones/storage. Init needs no vendor install or Magento mount. For broader execution checks verify actual mounts, vendor/toolchain parity against locks and isolated sandboxes first. Stop and report unavailable prerequisites. Never empty shared Docker storage. Use verified staged candidate assets for installed proof without publishing; distinguish simulated evidence from real Docker observations. Recheck required local and hosted gates on final clean HEAD.

## Apply evidence

Policy unchanged since planning. Test discovery also found init in the benchmark copy,
Git settings, publication, dependency snapshot and GraphQL CLI fixtures. Synthetic
successes now use exact metadata and isolated image stores. The release inventory
includes `project_images.py` and both generated bootstrap scripts.

**A1–A3 (real Docker).** On Linux amd64, each cold run used a separate empty
Docker 29 daemon, a clone of the delivered pin and the selected v1 paths above.
Verified all six checksums per store. Recorded Docker arguments while forwarding to
the daemon with the candidate build inputs copied to its filesystem. Source HEAD
was `23d347b20ebd3f6fffeb1f28291d7d719c5cfd0c` with the implementation in the
working tree. Each result preserved eight files, created none and reported all
suites configured. Only inspect, build and pull occurred; container lists were
empty. Each daemon was disconnected from the network before repeating in another
checkout, which inspected five images and built and pulled zero.

| Magento / profile | Built | Pulled by reviewed child manifest | Verified local candidate ID prefixes (pair, unordered) |
| --- | --- | --- | --- |
| 2.4.7-p10 / m247 | php83, opensearch3 | mariadb118, rabbitmq43, valkey81 | `56ab5d8d2f63`, `5cdd5c2ae91c` |
| 2.4.8-p5 / m248 | php84, opensearch3 | mariadb118, rabbitmq43, valkey81 | `1a56c85a72c3`, `a77d7bc70c52` |
| 2.4.9 / m249 | php85, opensearch3 | mariadb123, rabbitmq43, valkey9 | `a207894fbcfc`, `dc095b8edb59` |

**A3–A7 (controlled Docker responses).** `distribution_test.py` exercises the
installed CLI across lock and release changes, offline hits, interrupted pulls,
removal, identity conflicts and invalid metadata. Its source test changes a dirty
Dockerfile. `init.bats` covers file recovery, rejection, concurrent processes
sharing a recording store, planned templates, output and redaction. Complete
observed staged package examples are in `docs/README.quickstart.md`.

**Live prerequisites.** Local staged PHP 8.4.29 / Composer 2.10.3 and Minimum
3.10.0-m2t.2 were built from the selected checkout, with isolated synthetic
installation metadata and actual Docker digests. No images or releases were
published. Fixture-owned runner tests need the named state mount, and a retained
GraphQL runner also needs a compatible search container before admission.

**A6 and regression checks.** Staged installation passed `project_initialization.py`
(unit, integration, grouped resume and source integrity) and `project_graphql.py`
(cold, warm and custom XML) for `src`, `.` and `shop/web`. The dependency store,
GraphQL adapter, inputs, sync and detached checks and DB SQL passed. The base
also failed the old detached and SQL fixture setup at search and runtime admission;
the repaired fixtures retain their original assertions. The local gate at
`5b09e7faec19a0b65bab734683b5dd770ca24552` verified `ev-20261229T210846Z-f2162cca`
(528 Bats, 162 installer, 18 benchmark, 22 site including four skips, shell,
PHP syntax and Compose checks). Repeat on final HEAD. Hosted `runner-image / test`
including variant smoke and Trivy remains a merge prerequisite.
