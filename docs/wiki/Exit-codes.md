# Exit codes

Check the command and reported stage first. `common.sh` defines 0 for success and the following M2T errors. A preparation failure cannot establish a PHPUnit outcome.

| Code | Meaning and response |
| --- | --- |
| 64 | Usage, invalid path or empty/skipped-only unit selection. Check arguments. |
| 65 | Worktree selection. Check `--worktree`. |
| 69 | Service or readiness failure; can also signal incomplete batch evidence. Inspect diagnostics. |
| 70 | Vendor preparation. Check Composer access and the bounded failure log. |
| 73 | Busy. Respect the owner and wait. |
| 76 | Platform mismatch. Compare PHP and extensions to the lock. |
| 78 | Configuration, ownership or unsafe recovery. Check the specific error before retrying. |

Once PHPUnit runs, typical native codes are 0 (success), 1 (failures) and 2 (errors). Check actual test counts and later recovery before claiming success. Git, SQL and tools can return their own statuses. A lookup status describes that query. For `logs`: 0 read, 1 unavailable, 64 invalid usage or unknown ID, 65 invalid worktree.

Interruption can yield 130. Ctrl+C on `m2t logs -f` stops only the reader; the run continues. After a producer interruption preserve the original result and inspect the same ID before any retry. Detached processes or partial state may remain.
