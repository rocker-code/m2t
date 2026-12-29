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
