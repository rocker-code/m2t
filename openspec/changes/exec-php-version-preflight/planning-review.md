# Planning review — issue #38

Reviewed against issue https://github.com/rocker-code/m2t/issues/38 and base `85865ace62da300769f1a30791446146bc3e06d5`; no approved `[DECISION]` comments or linked PR were found at planning time. Review is inline (no independent reviewer assigned). Exact proposal revision is the commit containing this review; revalidate if the artifacts change.

## Readiness and boundary

Issue states an observable goal and excludes arbitrary command bypass; the narrow version preflight outside a Composer project is expressly requested. The current `container-php-execution` project-selection requirement was read in full and is modified rather than silently ignored. Existing `cmd_exec.sh` requires a project before image and snapshot; `tests/cli/exec.bats` tests project selection and `tests/live/exec.sh` exercises dependency, Git, source and status boundaries. No new package, API, persistence, authorization or migration. No unresolved material decision. Existing flags, Composer tools and nonexact argv stay on the original path. Candidate future evolutions: none qualified; general vendor-free execution is explicitly out of scope.

## Requirement → implementation → proof

| Requirement / risk | Intended boundary | Proving check at Apply |
| --- | --- | --- |
| Exact version inside/outside project without copy/vendor/auth (T1/T3) | Early dispatch and runner-only Docker process | Bats Docker-argument checks and disposable `tests/live/exec.sh` real-Docker fixture; no source/vendor volumes or mounts |
| Explicit flags, Composer/GrumPHP and unknown commands remain safe (T2/T4) | Exact-argv/flag matcher; unchanged project path | `tests/cli/exec.bats` negative table; existing full-path live fixture for project-dependent, Git and writable cases |
| Streams, failure, interrupts, concurrent cleanup | Native `docker run`, stage timing and no shared mutable resources | Bats status/stream checks plus live isolated/concurrent invocation |
| Performance goal without unproven cause | Image/setup versus copy/vendor/tool stages measured separately | Cold/warm comparable host/image wall and stage timings; label insufficient samples provisional |

Before Docker tests: verify installed Docker daemon, image/toolchain, test fixture discovery and that live test uses disposable projects rather than the user's Magento checkout. Focus `tests/run.sh tests/cli/exec.bats` before the repository-required `tests/run.sh`; run `tests/live/exec.sh` as affected integration evidence. Tests are pending, not planning validation. No existing coverage or quality gate may be weakened for speed.

## Review result

Scope, code ownership, compatibility and test obligations align with #38. `openspec validate exec-php-version-preflight --type change --strict --json` passed 1/1 with no findings on the uncommitted artifacts; repeat and pin after commit. Baseline timing and >120-second cause are unverified; this is not a planning blocker because measurement is an explicit Apply task.
