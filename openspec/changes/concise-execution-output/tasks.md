# Tasks

## 1. Test and GraphQL capture

- [ ] 1.1 Replace forwarding `tee` in `run_registry.sh`/`cli.sh` with checked private log capture and bounded final result, preserving original functional exit status, signal cleanup, artifact/clock attribution and v1 run records; verify `tests/cli/runs.bats` covers success, early preparation error, write/drain failure, partial interruption and absent log.
- [ ] 1.2 Route test/GraphQL stage, runner and native PHPUnit output to the log; return only bounded transitions/error with verified phase/status, real duration and proven JUnit counts, retaining zero-discovery and GraphQL hygiene precedence; verify `tests/cli/timings.bats`, `tests/cli/graphql-command.bats` and focused runner tests assert log contents, no raw return and unchanged reports.
- [ ] 1.3 Update test/GraphQL help and README examples alongside output behavior and verify `tests/cli/help.bats` and documented `m2t runs show/verify/export` usage without changing export defaults.

## 2. Unit command

- [ ] 2.1 Add persistent private unit log/receipt to `cmd_unit.sh` across image, vendor, snapshot, PHPUnit, cleanup and caught interruption without registering an `m2t.run` kind; verify `tests/cli/unit.bats` proves log survives cleanup, options/JUnit/status are preserved, zero tests fail and caller output stays bounded.
- [ ] 2.2 Update unit help/README and verify examples and log location agree with actual output.

## 3. Exec command

- [ ] 3.1 Add persistent private exec log/receipt to both runner-only `php -v` and project-dependent paths in `cmd_exec.sh`, including early preparation, tool failure, caught signal, verified cleanup and log I/O failure, without changing literal argv, stdin, TTY, `--write`/`--git` or vendor cache; verify focused `tests/cli/exec*.bats` cases cover piped and interactive paths, log-after-cleanup, exit precedence and bounded return.
- [ ] 3.2 Update exec help/README and hook examples for the effective contract; verify existing hook tests and the documented explicit-data versus operational-output distinction.

## 4. Batches and agent consumers

- [ ] 4.1 Bound manifest child and batch operational returns in `cmd_batch.sh` while retaining private child `output.log`, batch integrity, resume/liveness and aggregate results; verify `tests/cli/groups.bats` covers several verbose children, failure, interruption and unchanged receipts.
- [ ] 4.2 Update `skills/m2t-integration-tests/SKILL.md` and any in-repository hooks/consumers relying on streamed stdout; verify skill examples and existing hook tests, and record #39/dependent-repository contract handoff without modifying another repository here.

## 5. Integrated evidence

- [ ] 5.1 Run focused Bats and representative isolated real-Docker success/failure/cleanup per distinct capture mechanism after checking actual mounted checkout, tools, fixtures and sandbox isolation; verify full log bytes and bounded caller output, then run repository-required final local/hosted gates without treating targeted proof as a substitute.
- [ ] 5.2 Record comparable base/candidate returned bytes and lines plus retained log/integrity proof, explicitly avoiding a fabricated token-savings claim; verify summary and test matrix against issue #46 acceptance T1–T7.

## Workflow follow-up

- After Apply, verification and strict validation, sync all seven delta capabilities, archive this change on the issue branch and inspect both archived and live specs in the same PR.
- Obtain independent final review and coordinate #39/#47 and external consumers against the delivered contract; no merge or deployment is authorized by these planning artifacts alone.
