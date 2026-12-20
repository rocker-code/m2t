# Spec Delta

## MODIFIED Requirements

### Requirement: Artifacts captured independently of report options
Each run directory SHALL capture the combined CLI output log, the phase timings and the JUnit report produced by PHPUnit, whether or not `--junit` or `--timings` were given. Explicit `--junit`/`--timings` paths SHALL keep receiving their reports with their current content and failure behavior.

#### Scenario: No report options
- **WHEN** `m2t test <path>` or `m2t graphql <path>` runs in an initialized project without `--junit` or `--timings` and PHPUnit produces a report
- **THEN** the run directory contains the output log, timings and JUnit report, and the record lists them as present

#### Scenario: With report options
- **WHEN** the operator passes `--junit <host-path>` and `--timings <host-path>`
- **THEN** those paths receive the same reports as before this change and the run directory also holds its own copies

#### Scenario: Old report after early integration failure
- **WHEN** a new integration run fails during prerequisite, preparation or service startup with an old container-side report still present
- **THEN** the new record marks JUnit absent/unverified with no counts, never copies the prior report and preserves the actual exit code

#### Scenario: Old report after early GraphQL failure
- **WHEN** a new GraphQL run fails before or during `prepare` with an old container-side report still present
- **THEN** the new record marks JUnit absent/unverified with no counts, never attributes the prior report to the run and preserves the actual exit code

#### Scenario: GraphQL preparation and test share timings
- **WHEN** a GraphQL run executes both `prepare` and `test` after an earlier run left JUnit and `graphql-timings.tsv` in the runner
- **THEN** this run clears both old files before preparation, preserves its preparation timings on entry to `test`, appends test and hygiene timings, clears only JUnit again before PHPUnit, and captures no prior run's JUnit or timing rows

#### Scenario: GraphQL test validation fails before PHPUnit
- **WHEN** GraphQL test argument or READY validation fails before PHPUnit
- **THEN** the registry records the original failure with no JUnit counts from an earlier invocation; verified preparation timings from this run may remain partial

### Requirement: Delivered snapshot boundary preserved
Code identity SHALL use the initialized project's actual scope-specific snapshot exclusions at the configured Magento root, never reading excluded host runtime secrets or treating templates and other copied inputs as runtime exclusions.

#### Scenario: Only an excluded runtime file changes
- **WHEN** a file excluded by the selected snapshot scope changes or is unreadable
- **THEN** identity capture does not read it, its content does not affect the fingerprint and it does not by itself make identity unavailable

#### Scenario: Versioned template changes
- **WHEN** a copied template such as `env.php.template`, a `.dist` file, project configuration or `app/etc/config.php` changes
- **THEN** its change affects code identity rather than being hidden by the runtime exclusion policy

## ADDED Requirements

### Requirement: Configured selection evidence
New test and GraphQL records SHALL retain the `m2t.run` v1 selection fields, use null for an absent adapter and identify the resolved safe configuration. Existing records and exports SHALL remain readable without reinitializing their worktrees. The manifest contents, template key and connection credentials MUST NOT appear in metadata.

#### Scenario: GraphQL selection without adapter
- **WHEN** a run starts using a configured functional XML
- **THEN** `runs show --json` identifies the selected XML and reports `selection.adapter` as null, and verification and export preserve the original run attribution
