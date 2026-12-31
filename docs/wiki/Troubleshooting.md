# Troubleshooting

Keep the worktree, command, scope, job, original exit, stage and ID. Run `m2t doctor` and `m2t status`. After failure use `m2t logs <id> --tail 30` privately. Distinguish preparation failures from actual PHPUnit results. Check [run history](https://github.com/rocker-code/m2t/wiki/Run-history) before retrying.

| Symptom | Check first |
| --- | --- |
| Installation or image pull fails | Check [channel and recovery](https://github.com/rocker-code/m2t/blob/main/docs/installation-global.md#failures-migration-and-recovery), network, release assets, digest, override and platform. An old CLI can survive failure. |
| Invalid selection (64/65) | Check `--worktree`, configured Magento root, quoted patterns, XML and executable test count. |
| Configuration (78) | Check Docker daemon access, Compose v2, `M2T_*`, authoritative configuration and missing suite inputs. For `project_not_initialized`, obtain permission before `init`. Preserve conflicting ownership. |
| Busy (73) | Wait for the owner. Silence during cold preparation is normal. Never unlock by deleting files. |
| Service readiness (69) | Read redacted health, cause and attempted recovery. Check host memory, Docker and `M2T_STARTUP_TIMEOUT`. Only the selected AMQP cookie `eacces` failure gets a single targeted restart and readiness check. Diagnose persistent AMQP, database, search or daemon failure before retrying. |
| Vendor (70) | Check readable `$HOME/.composer/auth.json` even on cache hits, host Python 3 and bounded Composer diagnostics. |
| Platform (76) | Compare locked PHP and extension requirements with the runner. Keep the lock intact. |
| PHP memory exhaustion | Check effective limit and peak. Split by module or review `M2T_PHP_MEMORY_LIMIT` with the operator. |
| Interrupted reader (130) | The producer continues. Check its original ID. For an interrupted producer preserve partial evidence and verify liveness separately. |

After correcting the cause, authorize [scoped recovery](https://github.com/rocker-code/m2t/wiki/Common-workflows) only if the selected environment needs rebuilding. Preserve busy, ambiguous and neighboring resources. Escalate unresolved findings to a human operator.

## Project setup stopped

If `m2t-setup` is missing, check [Installation](https://github.com/rocker-code/m2t/wiki/Installation) and reopen the intended project in a fresh session. Use [manual configuration](https://github.com/rocker-code/m2t/wiki/Configuration) on older releases.

Keep the original `m2t init --json` exit and `error_code`. Expect one v1 `init` result with a matching `exit_code`. If interrupted or inconsistent, verify any `created` and `preserved` files privately before retrying. Keep a completed template and restore a missing reviewed one from a trusted copy. Never paste its key, credentials, dumps or raw logs.

* `missing_magento_root`: check the three application markers and worktree. `ambiguous_magento_root`: select the intended application before writing.
* A reported `magento_root` means discovery succeeded. Check malformed metadata (`invalid_metadata`), an absent exact version (`ambiguous_version`) or conflicting pins (`conflicting_version`) with the project owner. `unsupported_version` can mean 0.4.3 found `src/` but rejected `2.4.8-p4`. Check the installed policy; preserve Composer files. Treat unavailable runtime fields as unknown.
* After early failure, empty `missing` lists can be initial values. When established, a missing `db/dump.sql` affects only GraphQL. Report Docker issues and the results of `m2t doctor` and `m2t status` separately. Neither check clears a failed initialization or proves that tests passed.

## Switch branches and retry a download

Check the active global CLI version and revision using the
[installation checks](https://github.com/rocker-code/m2t/blob/main/README.md#check-the-installation).
Install only with permission. Updates require an explicit request. The example
below uses the catalog CLI on `main`. Earlier releases such as `v0.4.2` need
Docker during installation and lack the `runtime` fields. Check the installed
release's instructions before relying on automatic selection.

With policy revision 2, suppose you move from Magento `2.4.7-p9` to `2.4.8-p4` in a worktree.
Check that the intended branch, Magento root, `composer.json` and
`composer.lock` belong together. Preserve local edits. With permission to
create missing project files, run from that worktree:

```sh
m2t init --json
```

1. **Check the selection.** Expect exit 0, `result: success`, `runtime.magento`
   `2.4.8-p4` and `runtime.profile` `m248`. Inspect the relevant suite's
   `missing` list. On `unsupported_version`, compare the installed release's
   `compatibility.json` with the [profile list](https://github.com/rocker-code/m2t/blob/main/skills/m2t-integration-tests/compatibility.md).
   Revision 2 covers `2.4.7`, `2.4.8` and `2.4.9`, plain or with a valid `-pN`.
   M2T 0.4.3 requires the exact fixture versions. Check for a release with
   base matching before requesting an update. A result for `2.4.8-p5`
   covers only that patch even though both patches select `m248`.
   Restore matching inputs with the project owner if they conflict. Never
   substitute a neighboring patch or bypass platform checks.
2. **Recover an interrupted pull.** For `docker_unavailable`, check daemon
   access and Compose v2. For `download_failed`, check connectivity, registry
   availability and disk space. After interruption, confirm the earlier
   process has stopped. Correct the cause and repeat `m2t init --json` in
   the same worktree. Missing images download on demand; verified images can
   be reused. Keep incomplete results and diagnostics private.
3. **Read the counts.** For example, `reused: 5`, `pulled: 0`, `built: 0`
   under `runtime` on success means all five required images were cached.
   Counts depend on configured suites. Share only the patch, profile and
   counts. On failure they describe completed work only. A cache hit says
   nothing about installed dependencies or test success.
4. **Run the selected test.** Follow the [unit example](https://github.com/rocker-code/m2t/blob/main/README.md#run-your-first-unit-test)
   with an existing test path. `unit`, `test` and `graphql` resolve the
   runtime again. Keep mutable state separate by worktree, suite and GraphQL
   job. A changed lock or runner can select another generation; an engine
   change gets separate database storage. Leave earlier generations and
   resources of uncertain ownership intact.

For `2.4.9`, distinguish the historical PHP 8.4 restore, consumer unit CI
and installed PHP 8.4 smoke from the PHP 8.5 native suite selection on
`main`. Check [matrix scope](https://github.com/rocker-code/m2t/blob/main/docs/wiki/Magento-Matrix.md)
and the [source workflow](https://github.com/rocker-code/m2t/actions/workflows/runner-image.yml)
for the tested revision.
