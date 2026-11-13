# Tasks

## 1. Diagnostic CLI and prerequisites

- [ ] 1.1 Add the `doctor` CLI path without scratch/state creation, implement explicit/implicit worktree resolution and usage/exit statuses; verify valid, absent and invalid worktree cases plus no host-state changes in `tests/cli/doctor.bats`.
- [ ] 1.2 Aggregate independent CLI/Docker/Compose/daemon/image checks and fixed safe recommendations, avoiding ensure/pull/build; verify failure propagation, uncached image warning, forbidden Docker verbs and image-ref sentinel exclusion on both streams with the logging Docker stub in `tests/cli/doctor.bats`.
- [ ] 1.3 Diagnose Composer credential *presence* with existing env-over-file precedence and no content/path disclosure, limited to applicable project checks; verify nonempty env, readable file, absent/unreadable file and secret sentinel not in stdout/stderr using Bats.
- [ ] 1.4 Document `doctor` invocation, statuses, exit meanings and no-mutation limits in CLI help and README; verify the documented commands and help expectations in `tests/cli/help.bats` and doctor Bats.

## 2. Managed-resource evidence

- [ ] 2.1 Inspect only M2T-labeled instance/exec/cache resources with read-only Docker probes and existing lock-file checks that do not create state or locks; classify active, cache, possible leftover and unknown conservatively; enforce the output allowlist (no raw names/labels/paths/probe streams) and verify locked/active resources, failed probes, spoofed prefix, absent container and injected name/label/path/stdout/stderr sentinels on both streams in `tests/cli/doctor.bats`.
- [ ] 2.2 Extend `skills/m2t-integration-tests/SKILL.md` and README with the distinction between a doctor observation, #36 cleanup and manual verification; verify examples against current command help and no instruction to delete an unproven orphan.
- [ ] 2.3 Add a focused isolated Docker smoke fixture for labeled active/disposable/cache resources, capture before/after inventories and verify doctor did not alter them; ensure fixture-owned cleanup only in fixture teardown. At Apply, compare #36 live merge state and merged lifecycle contract if already delivered; retain a final pre-merge recheck if it lands later.

## 3. Integration verification

- [ ] 3.1 Run focused `tests/run.sh tests/cli/doctor.bats tests/cli/help.bats`, full `tests/run.sh`, applicable image smoke and CI ShellCheck validation on the final candidate; verify no existing status/gc/exec behavior regressed and record exact commands/results, prerequisites and any skipped live evidence.

## Workflow follow-up

- After implementation tests, verify the requirement-to-code-to-test matrix and strict OpenSpec validation; archive/sync the change on this branch according to the OpenSpec workflow before PR.
- Immediately before #37 final validation/review and again before merge, check whether #36 merged since the last review. If yes, compare its exact delivered code/specs and lifecycle with doctor, update contract and tests where needed, rerun affected tests, strict validation and independent review on #37's new exact head; never merge on stale evidence. If no, document conservative behavior and pending #36 integration.
