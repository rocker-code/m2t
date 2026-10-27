## 1. Plan
- [x] Inspect orchestration, sandbox cleanup and existing runner workflow.
- [x] Define fixed scenario and measurement boundaries; defer thresholds to issue #1.

## 2. Implement
- [x] Add opt-in host/runner TSV phase reports preserving failure statuses.
- [x] Add fixed read-only scenario and benchmark-only bootstrap wrapper.
- [x] Add manual workflow, summary/artifacts/metadata and cleanup.
- [x] Document credentials, scope and nested timing limitations.

## 3. Validate
- [x] Add report/accounting/configuration tests and Bats timer checks.
- [x] Run available static checks and tests (CLI Bats, Python report tests, ShellCheck, Bash syntax, workflow YAML).
- [ ] Run Docker/Magento benchmark on GitHub after required secrets are configured.
