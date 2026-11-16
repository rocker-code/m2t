# Spec Delta

## MODIFIED Requirements

### Requirement: Existing behavior remains intact
Without `--manifest`, both commands SHALL retain bounded summaries, complete private logs with native PHPUnit diagnostics, exit precedence, report options, liveness checks, bounded finalization, readiness/snapshot safeguards, cleanup and isolation. With `--manifest`, batch and child returns SHALL be bounded; child logs and batch evidence SHALL remain complete and private. Grouping SHALL NOT alter consumer tests, PHPUnit config, required full CI discovery or suites.

#### Scenario: Existing command and regression suites
- **WHEN** the existing CLI and runner suites, including GraphQL hygiene/empty-selection and registry drain tests, execute after adding batches
- **THEN** their behavioral assertions for preserved selection, exit, evidence, cleanup and discovery remain valid; former live-stream assertions are replaced by bounded-return and log-content checks without weakening other checks

#### Scenario: Multiple child runs emit verbose output
- **WHEN** a manifest executes several groups whose PHPUnit processes emit verbose output
- **THEN** the batch return remains bounded per group and at termination, each child's full output remains in its private log and the batch receipt retains child references and verification
