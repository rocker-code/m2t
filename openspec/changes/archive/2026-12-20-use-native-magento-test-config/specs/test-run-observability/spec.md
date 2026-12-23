# Spec Delta

## MODIFIED Requirements

### Requirement: Run selection announcement
After argument validation and before Docker, image, vendor, lock or service work, `m2t test` and `m2t graphql` SHALL record the validated scope, resolved project configuration and selection in their private host log. Bounded return messages SHALL NOT expose untrusted selection values. Usage errors retain their existing exit codes and concise diagnostics.

#### Scenario: Filtered GraphQL run
- **WHEN** an agent runs `m2t graphql app/code/Vendor/Module/Test/ApiFunctional/GraphQl --filter AddToCartTest` with the initialized defaults
- **THEN** the log names GraphQL, configuration `phpunit_graphql.xml.dist` and the selected filter before the first stage; the caller sees only a bounded result

#### Scenario: Unfiltered integration run
- **WHEN** an agent runs `m2t test app/code/Vendor/Module/Test/Integration`
- **THEN** the log names integration scope, the resolved configuration and selection before the first stage

#### Scenario: Invalid arguments are rejected as today
- **WHEN** `m2t test` is run without any test path in an initialized project
- **THEN** a concise usage diagnostic is printed and the command exits 64 without running Docker

### Requirement: Resolved configuration announcement
Before starting PHPUnit, the runner SHALL record the resolved PHPUnit source in the private operational log using the selected suite's project settings and permitted explicit overrides. It SHALL never report a retired adapter or the private rendered copy as the source of that selection.

#### Scenario: Integration configuration named before PHPUnit
- **WHEN** `m2t test` runs in a worktree initialized with default integration settings and no `--config`
- **THEN** the log names `phpunit.xml.dist` before native PHPUnit output

#### Scenario: Explicit source named before PHPUnit
- **WHEN** a permitted override or project setting selects a custom XML
- **THEN** the log identifies that suite-relative source before native PHPUnit output
