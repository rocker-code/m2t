# Spec Delta

## MODIFIED Requirements

### Requirement: Truthful terminal result
On every exit path the CLI SHALL finalize its record with the original functional exit code and the phase reached, SHALL map exit 0 to `passed`, 130 to `interrupted` and any other functional code to `failed`, and SHALL record every expected artifact as present (with size and SHA-256) or absent (with reason). Registry failures SHALL be reported without inventing a complete available log or valid success evidence, while preserving an earlier functional nonzero code.

#### Scenario: Preparation failure
- **WHEN** service readiness fails with exit 69
- **THEN** the record is `failed` with exit code 69, phase `services`, the output log present if capture succeeded and JUnit absent with reason `not produced`

#### Scenario: Ctrl-C
- **WHEN** the operator interrupts a run during preparation or PHPUnit
- **THEN** the command exits 130, the record is `interrupted`, and any reports the runner already produced for this run are captured and marked partial

#### Scenario: PHPUnit failure with report
- **WHEN** PHPUnit fails tests and writes JUnit
- **THEN** the record is `failed` with exit code 1 and JUnit counts for tests, assertions, failures, errors and skipped

#### Scenario: GraphQL pass followed by failed restoration
- **WHEN** PHPUnit produced a passing JUnit but GraphQL baseline restore fails with 69
- **THEN** the record is `failed` with exit code 69, retains passing JUnit counts as test evidence only, preserves data hygiene diagnostics in its log and leaves the sandbox's DIRTY quarantine unchanged

#### Scenario: GraphQL assertion and restoration both fail
- **WHEN** PHPUnit exits 1 and subsequent GraphQL hygiene fails with 69
- **THEN** the record remains `failed` with exit code 1, preserves the distinct hygiene failure in its log and never replaces the earlier failure with a reporting or cleanup status

#### Scenario: Empty or skipped-only GraphQL selection
- **WHEN** PHPUnit returns zero but the GraphQL discovery guard rejects zero executable tests
- **THEN** the run is `failed` with exit code 64, never `passed` from the JUnit or per-test events, and hygiene and available report capture retain their existing behavior

#### Scenario: Registry I/O fails
- **WHEN** registry directory creation, lock acquisition, log-file write, JSON or checksum write fails while the command runs under `set -euo pipefail`
- **THEN** the error names evidence availability and never claims an accessible complete log or verified pass; an earlier nonzero functional result remains authoritative, partial evidence is recorded when possible and an unqueryable run ID is not announced

### Requirement: Existing CLI contracts preserved
The registry SHALL preserve functional exit-code precedence, instance isolation, locking, `m2t status` output and current `--junit`/`--timings` behavior. It SHALL capture native PHPUnit output and stage diagnostics in the private host log instead of forwarding them; the human result SHALL follow the bounded execution-output policy. It SHALL NOT silently alter the `m2t.run` v1 schema, `runs` query output or export privacy.

#### Scenario: Live output unchanged
- **WHEN** a test run prints PHPUnit progress
- **THEN** it appears in the host log rather than the terminal or CI default return while the bounded summary reflects the verified result

#### Scenario: Stage finalization and progress fail-open
- **WHEN** a run fails through bare shell exit, is interrupted, or cannot activate the PHPUnit progress payload
- **THEN** existing owned stage failure lines, original diagnostics and fail-open warning remain in the host log without duplicate finalization, and registry cleanup preserves the original status

#### Scenario: Readiness or snapshot failure before runner work
- **WHEN** service readiness fails or snapshot synchronization rejects unreadable input
- **THEN** existing recovery limits, status 69 or 78, isolation and no-early-report-export behavior are unchanged; the new host registry records the failed attempt without reading a previous runner report or updating the legacy last-run marker

#### Scenario: Advisory stage signal is not run proof
- **WHEN** a missing, stale or invalid runner progress-stage token is observed
- **THEN** the registry does not use it to prove activity, success or report ownership, and the existing generic failure-summary fallback remains unchanged

#### Scenario: Existing suites
- **WHEN** the existing CLI, timings, status, lock and GraphQL command suites run
- **THEN** they pass after output expectations are updated to the bounded contract without weakening report or status assertions
