# Design

## Context

See proposal.md. At m2t `149363f`, `cmd_test.sh` locks the instance only after vendor preparation, `m2t-sync` copies the read-only `/src` worktree to `/app`, and the single Compose project contains integration runner/DB/search/AMQP only. `m2t-run` provisions the integration database and executes integration PHPUnit; the existing reset wipes integration state. Rancho's pinned `48a85a6` GraphQL XML uses `TESTS_MAGENTO_INSTALLATION=disabled` even with `TESTS_CLEANUP=enabled`; its CI imports a versioned test dump, renders `env.php.template`, runs config import/upgrade/DI/reindex, and starts `php -S`. A fixture rollback exists for the Club product, but its HTTP cart mutation is not thereby proven to roll back. Local Rancho checkout is newer (`cea8813`) and dirty; use pinned committed inputs for baseline and recheck against the implementation target before live tests.

The integration benchmark artifact from m2t run `40451699868` (m2t `535e30b`, Rancho `dd557d5`) measured 159.760s cold (112.046s vendor; 19.941s services) and 43.508s repeat (41.259s PHPUnit; 38.425s bootstrap) for **two integration environment tests**. This is not a GraphQL baseline and does not justify a numeric performance claim. Rancho Heavy Tests workflow dispatch run `38966965514` passed at an earlier SHA, but its timings are not an equivalent m2t GraphQL baseline.

## Goals / Non-Goals

**Goals:** Keep existing integration behavior and lock semantics. Build a separate functional state machine and prove clean reusability, never equating an XML cleanup flag with installed-data rollback. Keep installed dependency sharing but isolate mutable state by worktree/job. Support both first-run disposable jobs and warm persistent runners with the same CLI.

**Non-Goals:** Modify Rancho's workflow or business GraphQL schema, generalize to REST/MFTF, install host tools, guarantee a numerical runtime target or assume all Magento projects have Rancho's dump/template.

## Decisions

### 1. Compatibility and identity

Add `graphql` dispatch and reuse argument/host report handling from `cmd_test.sh`, but give functional execution distinct volumes/configuration/database and an HTTP process, never reusing the integration sandbox directory/database. Keep `m2t test` identity, reset and defaults unchanged. `m2t graphql` uses the canonical worktree identity by default; an opt-in `--sandbox-id <CI-job-token>` selects a distinct Compose project by hashing canonical path plus validated token (no untrusted raw token as Docker name). Validate token syntax and require distinct identities for simultaneous jobs; a later serialized job MAY reuse the *same* identity only after lock acquisition and state/hygiene validation. The same identity gets an exclusive run lock across synchronization, preparation, HTTP testing, reset/down/gc; old integration locks remain effective. Document reset's default/explicit scope before implementing; choose default integration-only for backward compatibility and `reset --scope graphql` for functional. `down` removes the worktree's selected instance/scope, `gc` discovers resources by labels. Avoid a global named mutable sandbox shared by jobs. **Alternative rejected:** path-only identity in CI, which collides for persistent checkout paths.

### 2. Topology and runtime

Keep the existing read-only `/src` and `/app` snapshot approach. Add a functional runner/HTTP service sharing the *same* functional snapshot, vendor, generated and var volumes, functional DB and Valkey, with service DNS aliases for the project URL (e.g. `magento.test` mapped inside the Compose network, not `/etc/hosts` on the host) and no host ports. For simplicity, use a dedicated functional Compose project or profiles whose lifecycle cannot recreate the integration DB/tmpfs when GraphQL is enabled; provide a runnable HTTP server using the published runner image's PHP 8.4 tooling, and recreate/reload its process whenever the snapshot/config/generated code changes. Never sync/delete `/app` while the HTTP service or a test is reading it: hold the lock, stop/quiesce HTTP, sync, invalidate caches/OPcache/DI as needed, then restart HTTP and probe GraphQL. An opaque TCP healthcheck is insufficient. **Alternative rejected:** sharing the integration Compose DB and writable mount, since isolation and cleanup are not proven. Shared vendor is safe under existing key/lock; other shared services only if isolated per functional identity.

### 3. Explicit project preparation contract

Define a versioned, opt-in functional test adapter/configuration with declared dump, env template, PHPUnit config, service inputs, test-only crypt key, setup and hygiene policy. m2t provides the generic lifecycle; the Rancho adapter references Rancho's already versioned `docker/db/dump.sql`, `src/app/etc/env.php.template`, its `phpunit-rancho-graphql.xml.dist` and CI setup sequence without copying application-specific assumptions into the generic command. If a versioned adapter is absent, fail with a supported configuration error rather than assume all Magento projects are Rancho. Materialize `env.php` and test configuration only inside the sandbox; validate substitution completeness and deny external DB/search/queue/cache hosts or unapproved credentials. Composer auth remains confined to the one-shot vendor builder. PHP/Composer never required on host; image defaults to published for installed skill and local builds remain available from m2t source. **Alternative rejected:** copying a checkout's ignored `env.php` or using its existing development stack, which could expose production endpoints.

### 4. State machine, invalidation and recovery

Persist per-functional-sandbox metadata outside source (or in isolated volume) with phase/version/input hashes, DB identity/table/schema proof, image/vendor key, declared dump/template/config, module lists/registration, patches/schema/config/DI inputs and HTTP generation. States: ABSENT → PREPARING → READY → RUNNING → READY only after hygiene proof; any failed/interrupted/unknown transition → DIRTY. Mark each phase complete atomically only after its checks; compare actual database tables/setup/module state to metadata, not marker alone. Lost tmpfs or changed image/adapter/dump/lock requires rebuild or documented safe update; code/test-only edits sync/reload HTTP and invalidate relevant caches without reimport/compile/reindex. Config/module/schema/DI changes take the smallest *proven-correct* upgrade/config import/compile/reindex path; when dependency impact is unknown, fail closed to full rebuild. Log each decision and phase; stop retries after one bounded recovery attempt with reset guidance. **Alternative rejected:** mtime-only checks and one global success marker, which hide schema and cache drift.

### 5. Clean-state guarantee

Rancho's API fixture subscriber calls a rollback, but GraphQL HTTP requests run in another process and may commit database rows independently. After initial preparation and before any test, capture an isolated, validated clean-installed baseline of the functional database and mutable cache/index state; use the adapter's deterministic post-run cleanliness check for its selected workload (including fixture reversal and HTTP-persisted side effects) only when it proves the full affected state. Mark state DIRTY before tests, and return READY only after proof succeeds. If proof fails/is unavailable, restore that baseline before a subsequent run and verify it against current installation inputs; if restoration cannot be safely completed, leave DIRTY and refuse reuse with actionable reset. On interruption or abrupt loss, do not trust stale READY; repair/restore before any next run. Magento's temp/cache/index artifacts and Valkey state are part of the check/reset scope; if there is no complete applicable verifier for arbitrary selected tests, restore clean state rather than claiming universal fixture rollback. Restore is distinct from reimporting the source installation dump; record its actual cost, and never present it as a zero-cost repeat. The unchanged, verified-clean repeat avoids routine Composer/source dump import/full setup. **Alternative rejected:** disabling fixture isolation or trusting `TESTS_CLEANUP=enabled` as sufficient cleanup.

### 6. Results, readiness and CI finalization

Probe `/graphql` with a bounded lightweight query and parse a valid GraphQL JSON envelope before PHPUnit. Keep output streaming; validate nonzero discovered/executed test count via JUnit/listing or PHPUnit output, without treating zero-test status 0 as success. Distinguish setup/service/endpoint/zero-tests from PHPUnit 1/2; collect available JUnit/TSV/logs on failure before cleanup, preserving primary exit status. Build reusable error-report/export path rather than copy files only after a success. Document an opt-in sample GitHub Actions workflow (not Rancho pipeline edits) with a job-unique `--sandbox-id`, published image, Docker/Compose prerequisites, `if: always()` artifact collection after diagnostics, and an `always()` cleanup step with cancellation caveat and later `gc` for killed runners. Run both no-cache and compatible-cache scenarios; a disposable job never relies on installation persistence. **Alternative rejected:** silently marking skipped required CI jobs green or cleaning before artifact export.

## Risks / Trade-offs

- [Snapshot shared by CLI and HTTP while syncing] → exclusive lock plus HTTP quiescence/restart; prove both see edits and no concurrent reader sees a half-synced tree.
- [Composer overwrites tracked Magento test framework in throwaway build] → the snapshot remains authoritative; validate Rancho's declared overrides against installed vendor and preserve versioned test files, without executing its host-working-tree restore against the original source.
- [True clean-state detection may require expensive baseline restoration] → prioritize verifiable fixture cleanup, measure restores separately, fail closed on unknown data, do not weaken tests to meet time goals.
- [Mutable Valkey, generated artifacts and search indices outlive DB reset] → scope all resources per sandbox and include them in invalidation/restore.
- [Changed source with stale HTTP OPcache/config] → restart HTTP or explicitly invalidate process caches after synchronization; prove with altered business PHP in live GraphQL response.
- [Concurrent jobs collide on same explicit identity] → lock; document unique job/run/attempt identity and cleanup only exact labeled resources.
- [Published image/private package/Composer credentials unavailable] → surface image auth and vendor failures distinctly; no credential values in logs or instance containers.
- [CI hosted cost/benchmarks] → local/available evidence first; no arbitrary repeated hosted runs. Compare same workload, SHAs, cache state and resources; report runner-minutes separately from elapsed time.

## Migration Plan

Additive CLI and image release. Verify integration commands before/after, then document new optional GraphQL adapter and CI sample. Rollback stops using `graphql` and removes only its scoped instances, leaving integration and shared vendor caches intact. Image publication/versioning follows existing runner-image workflow after implementation review; planning neither publishes nor changes Rancho CI.

## Evidence matrix (issue criteria → scenario → proving layer)

| Criteria / issue scenarios | Spec scenarios | Planned proof |
|---|---|---|
| one command, fixture/HTTP, prerequisites (T1) | Functional command; fresh Rancho installation; responsive endpoint | Bats CLI/runner args + Rancho `PointsExclusiveAddToCartTest` live Docker with at least one JUnit test |
| reuse, no heavy repeat, cleanup (T2) | Unchanged repeat; fixture and HTTP mutation; equivalent workload | Repeat focused live test + logs/TSV + clean state before/after; compare first/repeat SHAs/images |
| code/test freshness (T3) | Business or test code edit | Live modified test and HTTP response; no reinstall; source status/metadata comparison |
| dependency/schema/config/DI changes (T4) | Installed-state inputs change | Unit/Bats invalidation cases + one representative live update; inspect reason/marker |
| isolation/integration preservation (T5) | Two worktrees and integration; host source integrity | Two Docker instances, integration before/after, source permission/ownership diff |
| interruption/loss (T6) | Unproven cleanup; database lost; preparation interrupted | Fault injection + live tmpfs DB restart and partial marker recovery |
| test/endpoint/zero-test failure (T7) | Empty/failed run; endpoint invalid; preparation failure | CLI/runner Bats + live filter with zero matches and service fault, inspect status/logs/JUnit |
| lifecycle (T8) | Functional reset; concurrent gc | Existing lifecycle Bats extended + two live instances under locks |
| CI cold/warm (T9) | Disposable runner; persistent cache; equivalent workload | Reproducible Docker/Actions sample no-cache and compatible-cache runs, assert count/results/TSV |
| CI path collision (T10) | Same checkout path different identities; same identity contention | Bats identity/locking + two isolated Docker jobs on same path |
| CI finalization (T11) | Successful/failed job; controlled cancellation/abrupt loss | Example job dry validation + controlled fault/cancel test, artifacts before cleanup, exact labels |

Focused runs are feedback, not a substitute for `tests/run.sh` and applicable image-smoke/live validation on the final candidate. This is a plan, not executed GraphQL test evidence.
