# Proposal

## Why

`m2t exec -- php -v` currently resolves a Composer project and prepares a source snapshot (and potentially vendor) before launching PHP, although printing the runner's PHP version needs none of those inputs. Issue [#38](https://github.com/rocker-code/m2t/issues/38) requests a narrowly proven preflight also usable outside a Composer project. A reported first run exceeding 120 seconds has not been reproduced or attributed to a phase; performance benefit must be measured rather than assumed.

## What Changes

- Recognize only the literal `php -v` argv when no project-dependent flags or project selector **were supplied** as a runner-only preflight; even `--worktree=` or `--composer-dir ''` disables eligibility. Run the eligible command without source mounts, snapshot, vendor, Composer manifests or credentials, from inside and outside a project.
- Retain the existing full execution and its validation for every other command and for `--worktree`, `--composer-dir`, `--git`, `--write` or `--require-coverage-driver`, even if argv is `php -v`. Unknown commands never get a bypass.
- Log skipped phases and elapsed applicable stages; preserve native streams, stdin/TTY behavior, actual exit status, interruption and cleanup. Document the narrow eligibility rule and cold/warm phase measurements without promising a fixed duration.
- Preserve the merged #36 exec ownership/recovery protocol: the fast path still performs bounded reconciliation, uses a per-invocation identity/receipt/lock and verifies container identity before interrupt cleanup; it creates no disposable source/vendor volume or vendor-cache lock.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `container-php-execution`: permit a strictly runner-only version preflight without a Composer project while preserving full project-mode guarantees.

## Impact

`skills/m2t-integration-tests/scripts/lib/cmd_exec.sh`, CLI/real-Docker tests, README and `skills/m2t-integration-tests/SKILL.md`. The existing `cli.sh` global-selector presence flag is reused. No Magento services, Composer cache identity, other commands or public flags change.
