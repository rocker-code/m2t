# Spec Delta

## MODIFIED Requirements

### Requirement: Observable, trustworthy unit results
The command SHALL retain the resolved target and applicable image, cache, snapshot, PHPUnit and cleanup stages in a private persistent host log; it SHALL return only bounded stderr transitions for long stages and a final summary/error with equivalent ID, available duration and log status. Native PHPUnit stdout/stderr SHALL be captured, not streamed. It SHALL retain PHPUnit's failure status, report a nonzero status for zero executable tests even when PHPUnit exits zero, and write a host JUnit report when explicitly requested.

#### Scenario: Passing, failing and empty filters
- **WHEN** PHPUnit passes a nonempty selection, fails an assertion, or returns zero after a filter selects no executable test
- **THEN** m2t returns success, the PHPUnit failure status, or a nonzero selection status respectively, with distinct bounded diagnostics and an accessible log when capture succeeded

#### Scenario: Native output and delayed non-TTY failure
- **WHEN** preparation and a test run take time and then fail while stdout and stderr are piped
- **THEN** no raw PHPUnit output is emitted by default, the persistent log retains the available stage and native output, the error identifies failing stage, status and log, and M2T diagnostics do not emit secrets

#### Scenario: Optional report and existing commands
- **WHEN** `--junit <host-path>` is supplied and the unit test fails, or existing `m2t test`/`m2t graphql` commands run
- **THEN** the unit report is exported if produced without masking the failure status; the existing commands retain their selection, service, report and exit-code behavior
