# Design

## Context

Current base `b2585db` declares per-sandbox Full search in `scripts/compose/{instance,graphql}.yaml`. The partial branch at `a7e4206` already contains Minimum packaging, digest pairing and release checks, plus now-obsolete in-place profile coordination. Preserve #60's GraphQL baseline/hygiene behavior and existing sandbox identity. The updated #61 makes these agent environments disposable and calls for retirement of all old M2T Full selections after Minimum is validated and available.

## Goals / Non-Goals

**Goals:** Single supported Minimum configuration; fail closed on legacy/unknown selection; clean Magento setup with scoped search and explicit lifecycle retirement.

**Non-goals:** Full fallback or arbitrary image overrides, managed profiles, in-place adoption or DB/data migration, search-triggered SQL comparison/restore or reindex recovery, rollback, new cleanup command or shared search.

## Decisions

### One resolution and standard Compose readiness

Keep the recipe in `skills/m2t-integration-tests/search/`: official 3.10.0 Linux x86_64 archive, upstream SHA-512 (recorded in `archive.sha512`), pinned independent Ubuntu base, multi-stage build with only extracted Minimum and bundled JDK in the runtime, non-root ownership and normal launcher. Reuse image smoke for readiness, exact distribution/version, UID, effective heap/CPU, G1/JIT and graceful stop. No hard RAM cap, swap changes or changes to Magento's caches, analyzers or index policy.

Resolve using the Docker **server** OS/architecture, not the local host; normalize amd64/x86_64. Only Linux amd64 is supported, with actionable failure before search pull/build or app mutation. Apply the same default 128m heap and two CPUs to both Compose paths; preserve the equal-heap `M2T_SEARCH_HEAP` override. Nonempty old `M2T_SEARCH_IMAGE` and `M2T_SEARCH_PROFILE` fail explicitly with unset guidance; neither is a supported switch. Internal clone builds are recipe-keyed; distribution resolves verified recipe/digest metadata, never an arbitrary override. Do not silently fall back if the supported image is unavailable or an extension requires an absent plugin.

Keep standard Compose service readiness with the existing bounded AMQP recovery and diagnostics. Reuse existing config rendering with resolved inputs and one owned writable search data role in existing lifecycle inventories. Search attaches only to the selected sandbox's default network, with no host port or shared DB network membership; #56/#57 do not change this contract. Keep image/config evidence for test and grouped test resume so different effective settings cannot resume incompatible results, without changing stable environment IDs or provisioning search from unit/exec or teardown.

### Refuse legacy or ambiguous state; use explicit existing lifecycle

Under existing scope locks, before provisioning the DB, stopping HTTP, or running any service replacement, use existing selected runtime/ownership inspection to prove the selection is new or its search runtime/backing is compatible Minimum. Check stopped containers, actual image ID and owned network/mount identity, as well as residual environment evidence when a container is absent. A missing container or no `m2t.kind` label is not proof of a fresh sandbox. Do not use a tag or container name as sole authority; reject conflicting or unprovable state without mutation. A failed fresh start can use normal readiness retry for compatible, provably owned Minimum; otherwise guide to scoped lifecycle rather than adding an on-disk transition journal. Incompatible image/backing or heap changes that would replace unverified state require explicit recreation.

Keep `down --dry-run`, confirmed `down` and explicit `reset` on their current inventory/guard path, independent of platform validation, legacy search overrides, image resolution or any need to start search. Inventory selected named search backing; preserve current handling of foreign/anonymous storage. Test/GraphQL, grouped test and ordinary readiness must never call teardown automatically. Existing scope ownership, DB/SQL activity and detached runner checks remain authoritative; stopped search alone proves neither ownership nor sandbox quiescence.

### Reuse the release workflow and installed proof

Keep the existing partial branch's read-only PR/main/manual image checks and tag-only split in `.github/workflows/runner-image.yml`: publish immutable `ghcr.io/rocker-code/m2t-opensearch` and matching runner coordinates, verify exact published amd64 digest and provenance/SBOM/licenses/security, then run the official exact-revision install/installed CLI smoke with consumer-read credentials on a fresh fixture. Match the running search service reference and image ID to the digest paired in the installed package. Promote runner aliases to that tested runner digest only after this proof; failed proof leaves aliases unchanged. Keep approved runner/image consumers usable, including prior installer revisions and clone/skill recipe discovery, without promoting branch candidates or exposing a shared runner or test sandbox. Existing release scripts and checks already cover this shape; avoid additional release tooling.

## Partial implementation disposition

Apply this revision in forward commits on the existing branch; preserve all earlier commits and evidence.

| Existing area at `a7e4206` | Disposition for Apply |
| --- | --- |
| `skills/m2t-integration-tests/search/`, `tests/search-image-smoke.sh`, installer digest metadata, `scripts/{release-images.py,smoke-released-search.sh}`, workflow publication and provenance checks | Retain and revalidate; trim stale override/fallback docs and prerequisites. |
| `lib/search_runtime.py`, `lib/search_service.py`, `lib/search_ownership.py`, `lib/instance.sh` and test/GraphQL/batch consumers | Keep the small Minimum resolver, necessary read-only guard/ownership checks, Compose settings and scoped lifecycle role. Remove profile selection, custom image selection, legacy adoption, generation-switch journals, reserve/cancel/replace/retire/attest-for-transition actions, fallback and transition-specific shell paths. Retain existing application quiescence/ownership checks; don't introduce a second lifecycle coordinator. |
| `runner/bin/m2t-{catalogsearch-reindex.php,graphql-search-transition.sh,search-sql-proof.php,integration-search.php,integration-search-check}` and #61-specific glue in GraphQL baseline/runner and integration phases/operation, SQL guard and test routing | Remove the in-place SQL proof, recovery, reindex, event and transition-only gates; retain the prior #60 baseline, restore/hygiene, Magento installation and existing SQL/operation protections from base. Inspect each hunk rather than reverting commits or deleting unrelated behavior. |
| `tests/fixtures/graphql-search-proof.sql`, `tests/runner/{graphql-search-transition,search-sql-proof}.bats`, migration-only cases in search service/discovery/ownership, routing and docs | Remove obsolete transition coverage and references; adapt existing tests for Minimum boot, legacy refusal, exact scoped lifecycle and provenance. Do not carry former completed checkboxes as proof of the new contract. |

## Rollout

1. Validate fresh Minimum and legacy refusal against the disposable fixture; publish only through the separately authorized release. Confirm the immutable installed pair actually works before retiring any live Full selection.
2. Inventory all Full M2T agent candidates read-only by Docker context, checked-out worktree, exact scope/job and existing M2T lifecycle ownership. On this executor, the three stopped candidates observed under Rancho #447/#448 are leads only. No evidence here authorizes removing them. Keep rollout on the executor owning the sandbox; CI/consumer fixtures must be isolated from any shared runner/test environment.
3. For every verified, quiescent selection, preview using `m2t --worktree <checkout> down --scope integration --dry-run`, or `down --scope graphql --sandbox-id <exact-token> --dry-run` for a named GraphQL job (omit token only for a proven default job). Confirm the exact disposable target and use the same selection with confirmed `down` (or explicit scoped `reset` for recreation) under existing locks. Both may discard that selection's database. Never use unscoped sweeps or remove unrelated volumes, caches, shared DB infrastructure or Git checkouts.
4. Record each result, preserve active/unknown/failed candidates for later verified retry, and continue the verified selections. Reconcile the final inventory and blockers rather than claiming total retirement while candidates remain. Recreate only as needed with Minimum, using the usual test/GraphQL entry points; a new worktree or GraphQL token is also valid.

## Risks and evidence limits

- Plugin-free search requires strict dedicated isolation. ARM64 and arbitrary Magento extensions are outside the validated support.
- #59 measured 456.7 vs 2369.3 MiB peak cgroup charge on its 10k two-worker workload against a growing baseline, 507.8 MiB upgrade peak, and concurrent p95 117.6 vs 97.1 ms. These are historical, workload-specific measurements. Collect one short comparable candidate/control smoke; no repeated soak or tuning matrix.
