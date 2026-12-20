# Planning evidence — m2t #24

> Project names, local paths and test identifiers are anonymized where applicable.

## Scope, audit and readiness

- Issue: https://github.com/rocker-code/m2t/issues/24 ; milestone 2; body contains owner `[DECISION]` for unit first and default live/non-TTY observability; no comments or issue-linked PR at review time. Base `1a8155e1113c78e2e2e33148e764f339d6c580be`, branch `issue-24-container-unit-tests`, clean before scaffolding.
- Audit: `cli.sh` has no unit dispatch; `worktree.sh` resolves `<worktree>/src`, `image.sh` selects/pulls image, `vendor.sh` keys a complete read-only cache on composer.json/lock+image and sends Composer auth only to the builder, `m2t-sync` copies a read-only source into an isolated writable snapshot. Existing integration/GraphQL Compose files start DB/search/broker; they must not be used for unit. `run_registry.sh` identifies existing scopes and fingerprint exclusions; adding unit history implicitly would be a cross-contract change, so reuse live stage helpers but do not silently extend v1 history.
- Test project at revision `7c19aee5d070b374263045498e09567ef59d380d`: `src/dev/tests/unit/phpunit.xml.dist` bootstraps `./framework/bootstrap.php`, which requires `app/autoload.php`; the referenced `OrderCommandTest.php` exists. Files inspected via GitHub contents API. No Magento service/install is required by that bootstrap. It does not prove every unit test is service-free.
- #25 https://github.com/rocker-code/m2t/issues/25 is a separate generic, write-policy/Git-context proposal, explicitly says unit can reuse internals without a mount-write dependency. No hard dependency; potential CLI/helper conflicts require merge reconciliation, not preemptive generic architecture in #24. #26 GrumPHP remains separate.
- Readiness: objective, observable behavior, non-goals, repo/native reuse, Docker/source/security boundary, CLI/report/error handling, concurrency isolation, compatibility and dependencies all defined. Business authorization, persistence migration, API localization/state transitions: N/A (local unit runner, no user/DB/API state). No unresolved material choice or `[QUESTION]`; implementation details resolved from existing image/cache/snapshot patterns. Official OpenSpec root resolved by `openspec context --json`; schema `spec-driven`.

## Requirement/scenario → plan → evidence matrix

| Scenario | Acceptance / concrete risk | Boundary & planned change | Proving test/check |
| --- | --- | --- | --- |
| Class/default XML; explicit `--worktree`/config/filter | T1, configured Magento bootstrap | CLI selection/runner argv & unit cwd | New `tests/cli/unit.bats`, `tests/runner/unit.bats`; live consumer class in `tests/live` or equivalent documented smoke |
| Missing path, escape, config, option values with spaces | No false selection or arbitrary host path | host validation plus in-snapshot canonical validation | Bats valid/invalid argument and PHPUnit option-value cases |
| Edited/untracked code, two worktrees, no mutation | T2/T4/T5, isolated code and Git ownership | read-only worktree, per-invocation writable snapshot | Docker smoke two worktrees; hash/mode/uid and `git status`/index before-after; Bats snapshot cases |
| No services/installation, cleanup and signals | T1, T5, no heavy setup, no orphan on handled exit | one runner only, `--network none`, owned container/anonymous snapshot | Docker process/resource inventory + Bats mocked failure/interrupt/cleanup |
| Vendor hit, changed lock/image, absent auth/platform | T4, compatibility and preparation errors | existing cache key/locks and builder, no auth in test process | Existing `tests/cli/vendor.bats` + new unit focused cases and Docker cold/warm check |
| Passing/failing/empty/skipped-only tests and optional JUnit | T3, no false success, native status/report | fresh private JUnit, executable count proof, guarded export | Runner Bats with passing/failed/empty/skipped fixtures; live positive count |
| Delayed failure under pipe | OBS1, progress before completion without secrets | stage stderr + native streamed process I/O | Bats non-TTY delayed output/order/status with secret sentinel; live sample |
| Existing commands | Compatibility/CI preservation | scoped CLI addition, no Compose or existing test runner change | `tests/run.sh` full CLI+runner Bats; `tests/image-smoke.sh` when image modified |

## Test execution handoff

Existing patterns: `tests/cli/{vendor,worktree,progress,graphql-command}.bats` use `tests/cli/helpers.bash` and Docker stubs; `tests/runner/{args,live-progress,snapshot}.bats` exercise runner paths; `tests/run.sh [bats args]` builds the runner/test images and runs Bats in a test container. Focused feedback: `tests/run.sh tests/cli/unit.bats tests/runner/unit.bats` after creating those files. Final local gate: `tests/run.sh` and `tests/image-smoke.sh m2t-runner:dev`, plus `openspec validate magento-unit-tests-container --strict`, actual one-class Docker smoke on the fixture when credentials available. Docker Engine 29.9.3 / Compose v5.7.0 available here; `bats` not installed on host, provided via `tests/run.sh`. `COMPOSER_AUTH`/`M2T_COMPOSER_AUTH_FILE` needed only on cold vendor miss; do not expose their values. Use a disposable Docker namespace/unique name and serialize resource-intensive live checks against other workers; never mount the m2t worktree as a Magento consumer. Include positive test count, app SHA+dirty state, runner image ID, vendor key/cache state, status and path to redacted-safe evidence. No tests executed during planning.

## Performance/cost preservation lens

This issue introduces a new unit command, not a CI optimization or test-selection rewrite. Base runner-image CI at https://github.com/rocker-code/m2t/actions/runs/42536295945 passed on the base SHA but contains no comparable unit runtime. Historical 3m12s/655 MB vendor-build spike in `openspec/changes/integration-test-runner-per-worktree/design.md` is for another workload. Hypothesis: warm compatible vendor avoids another Composer install, while each unit invocation pays its isolated snapshot cost; benchmark cold and warm equivalent class/source/image on the same host and report preparation, snapshot, PHPUnit wall time separately. Do not claim a percentage improvement, weaken old tests, change hosted jobs or add shards. Rollback: stop using unit command, clean only verified unit orphans; existing vendor GC unchanged.

## Inline planning review / proposal approval checklist

- Issue traceability: all issue acceptance scenarios T1–T5/OBS1 map above and to new spec; GrumPHP, generic exec, service stack and CI refactor are excluded.
- Architecture/security: isolated read-only source, disposable writable snapshot, network-free test runner, compatible vendor lock, builder-only auth, no host socket; unchanged integration/GraphQL lifecycle and existing OpenSpec specs.
- Correctness: filter/option-value parsing and symlink escapes are explicit; empty/skip-only selection needs JUnit proof, nonzero PHPUnit status takes precedence; report ownership and cleanup failure have tests.
- Validation: `openspec validate magento-unit-tests-container --strict` must run against exact committed planning revision; no runtime/CI claims from planning. No independent planner was dispatched (not requested); this inline review covers the boundary changes, and later `pr-audit` remains independent.
- Result: agent planning approval for Apply once exact SHA and strict validation are recorded in durable issue comment. No owner approval checkpoint required by project protocol.
