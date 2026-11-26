# Tasks

## 1. Integrate the target baseline and define ownership

- [x] 1.1 Integrate the latest target main into the implementation checkout without dropping this proposal or unrelated work; reconcile the `sandbox-sql-execution` delta for logical database selection and preserve current output/agent-guidance contracts. Verify the exact base SHA, complete spec delta application and `openspec validate persistent-agent-development-environment --strict`.
- [x] 1.2 Add versioned project/worktree/job environment identity and private ownership records using the existing state-root conventions. Verify CLI tests for linked worktrees, non-Git Composer projects, same-basename projects, path relocation and digest collisions.
- [x] 1.3 Add admission/scope/workspace locking and ownership validation with the ordering in design decision 8. Verify busy/no-wait, concurrent independent worktrees and all-or-nothing admission for worktree-wide teardown.
- [x] 1.4 Document identity and resource lifetime in the environment/lifecycle Wiki and agent guidance. Verify examples select the intended worktree and distinguish persistent components from invocation scratch.

## 2. Introduce shared durable MariaDB

- [x] 2.1 Add a separately owned internal shared-infrastructure Compose definition with immutable image/configuration compatibility checks, health checks, named data volume and restart policy. Verify focused Docker tests for first start, warm reuse, incompatible image refusal and no published host DB port.
- [x] 2.2 Add crash-recoverable database/account provisioning intents and the private server-side ownership catalog, keeping administration in an ephemeral helper. Verify interrupted provisioning, existing foreign-name refusal, missing catalog/host record and no administrative secret in persistent runtime environments.
- [x] 2.3 Generate bounded database/account names and separate random credentials per scope/job; escape exact-database grants and inspect effective privileges. Verify live access succeeds only for the owned database, including cross-worktree, cross-scope and wildcard-name denial.
- [x] 2.4 Adapt integration and GraphQL Compose/provisioning to the shared service while retaining separate mutable application services and databases. Verify two worktrees and two scopes produce one compatible MariaDB server and four independently addressable test databases.
- [x] 2.5 Document persistence, compatibility failure, storage ownership and reset boundaries. Verify container stop/start and recreation against the same volume retain a sentinel in each database without importing/reinstalling solely for restart.

## 3. Unify installed dependency preparation

- [x] 3.1 Implement dependency format v2 in the shared vendor layer with manifest/lock/directory/runner/options and recognized install inputs; preserve legacy volumes without adopting them automatically. Verify key tests for each input and no invalidation on ordinary business/test PHP or excluded runtime-secret changes.
- [x] 3.2 Add deterministic safe path-package discovery/content identity and materialization. Verify unchanged-lock edits, additions/removals, changed symlink targets, escaping/dangling links and different package bytes in matching-manifest worktrees using CLI and Docker fixtures.
- [x] 3.3 Route all four command types through one installed revision API; scope opaque script/plugin outputs by environment rather than forcing fresh install on every invocation. Verify a Magento-like plugin fixture installs once across repeated exec/unit/test preparation and an opaque input refreshes after explicit reset.
- [x] 3.4 Publish new immutable generations only after successful install, input recheck and completion receipt, using builder/use locks and the existing download cache. Verify simultaneous preparation, changed inputs mid-build, failed/interrupted build, incomplete marker and concurrent GC never expose or overwrite partial/in-use vendor.
- [x] 3.5 Add `reset --scope vendor` with forced environment refresh generation and application-phase invalidation, without deleting another environment's referenced vendor. Verify a same-lock refresh rebuilds once and does not run setup upgrade or reset databases merely for PHPCS.
- [x] 3.6 Update dependency/credential documentation and help to distinguish installed-state reuse, custom local-input reset and optional independent audits. Verify cold/warm fixed-credential preflight and builder-only credential confinement still pass without host vendor use.

## 4. Reuse PHP environments for exec and unit

- [x] 4.1 Introduce the lightweight persistent PHP tool/unit runtime and separate execution workspaces, reusing compatible existing preparation. Verify first/warm exec and unit calls leave the runtime available, run current uncommitted code and start no MariaDB/search/queue/HTTP services solely for those commands.
- [x] 4.2 Preserve sanitized source refresh and invocation scratch cleanup so tool edits cannot contaminate later tools/tests. Verify default PHPCBF-style edits remain isolated, host hashes/permissions stay unchanged and later execution sees current host bytes.
- [x] 4.3 Preserve `--write`, `--git`, linked-worktree alternate index, UID/GID, literal argv, stdin/TTY and coverage checks with invocation-scoped helpers where needed. Verify `tests/cli/exec.bats`, hook/unit suites and focused live regressions include authority not persisting to a later command.
- [x] 4.4 Attribute and stop only invocation processes on interruption, preserving persistent runners and refusing reuse while detached liveness is ambiguous. Verify failure/interrupt status, bounded logs, legacy orphan recovery and no removal of shared/persistent resources.
- [x] 4.5 Update exec/unit/help/hook documentation and `skills/m2t-integration-tests/` guidance for persistent reuse and explicit authority. Verify the strict unselected `exec -- php -v` fast path remains project/vendor/credential independent.

## 5. Make Magento preparation phase-specific

- [x] 5.1 Implement versioned atomic per-phase input/success receipts tied to dependency and backing database state. Verify failed/interrupted phases never publish success and valid receipts survive runtime restart without reinstall solely for a changed container ID.
- [x] 5.2 Generate private effective PHPUnit XML, install configuration and snapshot-only runtime settings from selected project templates. Verify relative paths, custom bootstrap/suites/filter behavior, worktree/job-specific DB/HTTP settings and no modifications to consumer-owned or versioned configs.
- [x] 5.3 Split GraphQL dependency/baseline/setup/DI/index decisions instead of bundling them under one rebuild. Verify unchanged repeats and ordinary PHP/test edits skip install, dump import, setup upgrade, full DI compile and full reindex while source is current.
- [x] 5.4 Track module/schema/setup/patch inputs and apply supported scope-local upgrade/config import, with explicit reset guidance for changed already-applied patches or unsupported integration sandbox upgrade. Verify a new patch/module change affects only the selected database, and failure leaves application readiness invalid.
- [x] 5.5 Track DI configuration and stable PHP class/constructor signatures separately from method bodies, and use index validity/configuration for targeted indexing. Verify constructor/DI changes refresh generated state, ordinary method edits do not trigger full compilation and invalid indexes receive only necessary recovery.
- [x] 5.6 Preserve GraphQL baseline/HTTP fixture hygiene independently of installation receipts, quiescing HTTP during refresh. Verify repeat mutation tests, interruption, DIRTY restore and deleted/empty DB recovery without trusting a marker or `TESTS_CLEANUP=enabled` alone.
- [x] 5.7 Document the invalidation table and ordinary-edit/setup-upgrade examples. Verify logs explain each reused/invalidated phase and distinguish test-data hygiene from reinstall or upgrade.

## 6. Implement targeted teardown and lifecycle diagnostics

- [x] 6.1 Extend down with worktree-wide default, explicit scoped selection, `--dry-run`, interactive consent and noninteractive `--yes`. Verify preview is mutation-free, no-consent calls delete nothing and an active/unverifiable selected process blocks deletion before any selected resource is removed.
- [x] 6.2 Implement intent-based exact database/account and environment-resource removal with retryable partial failure. Verify disconnected/stopped MariaDB retains pending ownership, retry finishes the same deletion and foreign or changed identities are preserved.
- [x] 6.3 Update reset and GC to share exact ownership/activity checks and preserve the shared MariaDB volume/service/network, other environments, referenced vendor and retained evidence. Verify worktree teardown leaves Git directory/files/index/branch/registration byte-for-byte intact and a later command lazily recreates its environment.
- [x] 6.4 Update status/doctor for shared service health, logical DB ownership, preparation/upgrade readiness, legacy entries and pending deletion; report shared disk usage once. Verify read-only diagnostics do not provision/start/clean resources or leak credentials.
- [x] 6.5 Adapt current-main `db:sql` targeting and privilege checks to shared infrastructure: fixed trusted read-only verification in the existing isolated ephemeral admin helper, no caller SQL or administrative secrets/configuration/catalog/ownership-secret disclosure, and caller SQL exclusively through the existing scoped account. Verify CLI/live isolation, catalog/mysql/cross-DB denial, changed-grant/pending-operation refusal without fallback, no start/provision/repair/reconcile/grant or database/catalog/ownership mutation by verification, continuously held admission/scope locks through verification/execution/accounting, XML/stdin, native status, partial effects, secret-safe failure and GraphQL READY invalidation.
- [x] 6.6 Update lifecycle help, Wiki, skill and repository-owned CI finalizers for `down --yes`/scoped cleanup, vendor reset and legacy migration/rollback. Verify all maintained examples retain diagnostics before deletion and never imply worktree removal or shared-server teardown.

## 7. Verify the complete development loop

- [x] 7.1 Run repository lint, CLI, runner and installer/agent-guidance regression gates on the exact implementation head. Verify existing run/batch schemas, grouped-lock behavior, result/status precedence, empty-selection gates and bounded-output policy remain unchanged.
- [x] 7.2 With a candidate image and identified Magento consumer revision, measure cold then warm PHPCS/GrumPHP/unit/integration/GraphQL loops and one ordinary code edit. Record immutable image/input identities, install/upgrade counts, source/vendor/tool phase times and actual positive-test outcomes; verify warm tools perform zero additional installs and no unnecessary setup upgrades.
- [x] 7.3 Run targeted lock/manifest/path-package, module/patch, constructor/DI and index changes; verify only affected phases run, code/package updates are visible and failure never becomes reuse success.
- [x] 7.4 Run simultaneous two-worktree/scope/job flows, provisioning races, partial teardown, reset/GC contention and detached-process recovery. Verify one compatible MariaDB server, per-database permissions, no cross-state contamination and preservation of active/unowned resources.
- [x] 7.5 Exercise controlled database/runtime stop/start and container recreation against owned persistent volumes, plus lost DB/incomplete receipts and legacy-environment transition. Verify valid installations are reused without source-dump import/setup solely for restart; document a separate operator-controlled host-reboot check without rebooting the host automatically.
- [x] 7.6 Run `openspec validate persistent-agent-development-environment --strict` and review code/tests/docs against every delta on the final base. Verify published-image delivery remains a separately reported existing release gate rather than claiming a local candidate proves delivery.

## Workflow follow-up

- Review the proposal and its explicit breaking revision of #45 before implementation; planning authorization does not authorize Apply, issue edits, commit/push, merge or deployment.
- After implementation and required review, sync/archive through the official OpenSpec workflow. Keep publication/consumer validation under the repository's existing delivery process.
