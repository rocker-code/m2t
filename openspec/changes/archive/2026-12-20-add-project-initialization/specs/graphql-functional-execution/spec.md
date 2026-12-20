# Spec Delta

## MODIFIED Requirements

### Requirement: Functional GraphQL command
The CLI SHALL run the selected Magento API-functional GraphQL PHPUnit tests with `m2t graphql` from the initialized worktree using its project configuration without manual host or application configuration per run. It SHALL preserve `m2t test` selection, sandbox and report behavior while applying the shared bounded-output contract. Legacy GraphQL adapter selection SHALL be rejected.

#### Scenario: Target a module or test file
- **WHEN** an operator runs `m2t graphql <path>` from a worktree containing a configured GraphQL functional suite
- **THEN** the CLI resolves the path relative to its Magento root, prepares its own HTTP sandbox and runs only the selected file or directory through that suite

#### Scenario: Pass PHPUnit options and reports
- **WHEN** the operator supplies `--filter`, `--config`, `--junit <host-path>` and `--timings <host-path>` as applicable
- **THEN** the CLI safely forwards PHPUnit options, accepts only the configured functional XML for `--config`, captures operational output in the host log instead of streaming, and writes requested reports only to the explicit host paths

#### Scenario: Missing or invalid selection
- **WHEN** a test path is missing, outside the permitted Magento tree, or matches no files
- **THEN** the CLI rejects it before reporting any test success

#### Scenario: Retired selectors
- **WHEN** a GraphQL invocation includes `--adapter NAME`, `--adapter=NAME` or a nonempty `M2T_GRAPHQL_ADAPTER`
- **THEN** the CLI refuses the obsolete option with exit 64 or the obsolete environment setting with exit 78 before Docker, with migration guidance and no legacy fallback
- **AND** E2E `up --adapter NAME` retains its separate meaning
