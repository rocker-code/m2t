# Planning evidence — rocker-code/m2t#35

## Inputs and readiness

- Issue: https://github.com/rocker-code/m2t/issues/35 (body decision 2026-11-13: only `$HOME/.composer/auth.json`; comments checked, no later product decision). Related: #31, PR #33 merged at `0985c6f`; #38 still separately owns independent `php -v` path. Checkout base `85865ace62da300769f1a30791446146bc3e06d5`.
- Read-only audit/explore/ready: `vendor.sh:32-63` still uses override-only auth after cache miss; `cmd_exec.sh:177-301` has a separate optional override path after source copy; `cmd_test.sh:76-93`, `cmd_unit.sh:51-59`, `cmd_graphql.sh:67-98`, `cmd_batch.sh:447-477` perform preparation before credential validation. Tests `tests/cli/vendor.bats`, `exec.bats`, `groups.bats`, `unit.bats`, `run-registry.bats` and `tests/live/{exec,vendor-build,no-credentials,unit}.sh` cover relevant boundaries. Current `--help`/`status` do not call the vendor builder. `doctor` and `php -v` fast path are not yet in this checkout.
- Existing contracts inspected: `openspec/specs/container-php-execution/spec.md` (including all credential-boundary scenarios), `test-run-registry/spec.md` (record before preparation and secret redaction). Existing `global-m2t-distribution` change belongs to #31, not #35. No earlier #35 proposal or PR found. No cross-repository producer contract is required. The #31 administrative issue still says open while PR #33 is merged; it is an onboarding coordination item, not a hard blocker.
- Definition of Ready: observable successful build and early failure cases, precise sole source and no-fallback decision, non-goals, security confinement, old override migration, cache/record invariants and test examples are explicit in issue. No blocking product question. First complete slice includes cold and warm paths, failures, locked generic exec, docs and tests; #38 fast path is a separate delivery, not an evolution to duplicate. No qualified future-evolution candidate identified.

## Requirement → proving layer → proposed evidence

| ID | Scenario/risk | Layer / real consumer | Existing/new proof | Apply status |
| --- | --- | --- | --- | --- |
| T1 | Two worktrees, first vendor build from fixed HOME without overrides | Bats `tests/cli/vendor.bats` + Docker smoke `tests/live/vendor-build.sh` (`m2t_ensure_vendor`) | Extend isolated HOME fixture; inspect builder-only env and unchanged source | pending |
| T2 | Cache hit still requires fixed auth; no cache mutation on failure | Bats `tests/cli/vendor.bats`, `unit.bats`, test/GraphQL command stubs | New warm-hit/preparation-order checks and cache snapshot | pending |
| T3 | Legacy variables, Composer Home/XDG and local checkout secrets never used | Bats `tests/cli/vendor.bats`, `exec.bats` + existing snapshot exclusions | Existing stubs extended; ensure no local secret read | pending |
| T4 | Missing, permission-denied and invalid JSON fail with non-secret diagnostics | Bats `tests/cli/vendor.bats`, `exec.bats`; preserve `test-run-registry` run ID | Isolated HOME; explicit status, no Docker/cache and safe run metadata | pending |
| T5 | Generic locked exec cold/warm, builder-only secret, tool receives none | Bats `tests/cli/exec.bats`; live `tests/live/exec.sh`, `no-credentials.sh` | Existing env/snapshot checks moved to fixed HOME | pending |
| T6 | `--help`, `status`, lockless exec unaffected; #38 independent php -v only when delivered | Bats `tests/cli/exec.bats`, help/status tests | Existing direct entrypoint tests; no new #38 implementation | pending |
| T7 | Group manifest/resume fails before state/image creation | Bats `tests/cli/groups.bats` | New preflight ordering and preserved grouped evidence | pending |
| T8 | User-facing migration and CLI behavior | Documentation/CLI checks | Help output, skill and README/Wiki grep for stale manual-export guidance | pending |

Pre-flight in Apply: isolate `HOME`/`XDG_STATE_HOME`, confirm Bats fixtures and Docker stub can run, Docker daemon/runner image for live tests and actual Magento checkout for real vendor builds; preserve image/cache/worktree baseline and never use a real credential in stubs or commit fixtures. `tests/run.sh` builds Docker images and runs Bats; `.github/workflows/runner-image.yml` runs ShellCheck, bats/image smoke. Focused Bats sample before broad suite; local result is not hosted CI proof. Shared configuration consumers: vendor CLI, generic exec, grouped mode, skill/README/Wiki, live scripts and registry; no unrelated source module or database migration. Policy references reviewed from installed global skills at this base revision; Apply must recheck current policy.

## Inline planning review

Reviewed proposal, three delta specs, design and tasks against issue and checkout. No unresolved material choice. The accepted breaking change is explicit; no fallback is promised. Existing `test-run-registry` pre-preparation run ID is retained even when auth fails, and no cache/service starts. Existing protected runtime-file scenarios are retained verbatim in the modified exec requirement. The security boundary is limited to a builder whose environment is inspectable while running; no persistent secret is claimed. Python 3 is a global installer prerequisite (`scripts/install.sh`, `scripts/update.sh`); Apply must confirm runtime availability on direct-checkout installations and preserve the no-host-PHP/Composer contract. No independent reviewer process was available in this worker; this is an inline review, not independent approval.

Planning command: `openspec validate fixed-composer-auth-for-vendor --strict` → `Change 'fixed-composer-auth-for-vendor' is valid`. Rerun against the final pinned commit before Apply. No production code, Docker test or PR was performed in planning.
