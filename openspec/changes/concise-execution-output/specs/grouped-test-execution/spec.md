# Spec Delta

## MODIFIED Requirements

### Requirement: Existing behavior remains intact
Without `--manifest`, integration and GraphQL SHALL keep bounded execution summaries, private complete operational logs, native PHPUnit diagnostics in those logs, exit precedence, report options, liveness verification, bounded finalization, readiness/snapshot safeguards and cleanup/isolation behavior. With `--manifest`, batch and child operational returns SHALL remain bounded while child logs and batch evidence remain complete and private. Grouping SHALL NOT modify consumer tests, PHPUnit configuration, required full CI discovery or suite obligations.

#### Scenario: Existing command and regression suites
- **WHEN** the existing CLI and runner suites, including GraphQL hygiene/empty-selection and registry drain tests, execute after adding batches
- **THEN** their behavioral assertions for preserved selection, exit, evidence, cleanup and discovery remain valid; former live-stream assertions are replaced by bounded-return and log-content checks without weakening other checks

#### Scenario: Multiple child runs emit verbose output
- **WHEN** a manifest executes several groups whose PHPUnit processes emit verbose output
- **THEN** the batch return remains bounded per group and at termination, each child's full output remains in its private log and the batch receipt retains child references and verification
