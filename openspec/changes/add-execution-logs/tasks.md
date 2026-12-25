# Tasks

## 1. Capture the project association

- [x] 1.1 Publish the private selection file through `output_capture.sh`, `cmd_unit.sh` and `cmd_exec.sh` at the boundaries in the design. Extend `unit.bats` and `exec.bats` to prove T2 before finalization, including custom roots, missing clocks, publication failure and the independent PHP preflight. Verify original summaries, status, private permissions and no sensitive fields.
- [x] 1.2 Document ID-only history and the two stores in `docs/wiki/Historico-de-execucoes.md`. Verify `groups.bats` still isolates dependency preparation and `runs.bats` still reads historical v1 evidence.

## 2. Read and follow one private log

- [x] 2.1 Dispatch `logs` in `cli.sh` and implement strict arguments, safe private opens and bounded byte reads in `lib/logs.py`. Add `tests/cli/logs.bats` T1/T4/T5 for four producer IDs, separated channels, offline operation, invalid inputs, empty and growing files, zero lines and unchanged evidence.
- [x] 2.2 Resolve current and explicit roots and rank published starts across stores. Prove T2/T4 with real metadata shapes, interleaved worktrees, ties, missing or conflicting associations, unsafe metadata and no fallback after selection.
- [x] 2.3 Implement both follow flags, continued identity/access checks and reader-only interruption. Prove T3/T4/T5 using time-bounded synthetic local processes, including loss of the target, no switch and a producer write after SIGINT to the reader.
- [x] 2.4 Check the effective signature, then update English help and `docs/wiki/Comandos.md` with selection, channels, statuses, sensitive output, the #46 exception and separate operator and agent examples. Verify T6 in `help.bats` and review the examples against T1–T5.

## 3. Deliver the agent policy and reader together

- [x] 3.1 Highlight explicit follow authorization, summary-first diagnosis, limited failure excerpts and forbidden workarounds in `skills/m2t-integration-tests/SKILL.md` and `docs/wiki/Agentes.md`. Reconcile waiting, success and reuse advice in the skill, history and daily-use guides. Extend `agent_guidance_test.py` and manually check T6 for contradictory instructions.
- [x] 3.2 Recheck supported release inventories, add the reader to `scripts/distribution.py` and regenerate both bootstraps. Run `package_test.py`, `bootstrap_test.py` and `distribution_test.py` with the new library tracked. Prove exact inventory, supported version selection, both installed skill destinations and an installed bounded read against synthetic state (T6).

## 4. Check the combined change

- [x] 4.1 Follow the design preflight before expensive runs. Run `tests/run.sh tests/cli/{logs,runs,run-registry,progress,graphql-command,unit,exec,groups,help}.bats` and the focused installer cases before broad validation. Record T1–T6 and #46 regression results, including unchanged exit precedence and report behavior.
- [ ] 4.2 Check the current `.github/workflows/runner-image.yml` test job: ShellCheck, distribution shell syntax, `python3 -m unittest discover -s tests/installer -p '*_test.py'` and equivalent benchmark discovery, full `tests/run.sh`, runner smoke, Linux amd64 search build and both smoke cases, benchmark PHP syntax and Compose rendering. Verify `openspec validate add-execution-logs --type change --strict` and report any missing proof separately.

## Workflow follow-up

- After verification, synchronize the three deltas through archive and update the changelog. Record and verify required local checks on the final clean commit. Confirm the hosted `runner-image` test job independently on the candidate SHA; tag-only publication and manual consumer workflows are outside this change.
