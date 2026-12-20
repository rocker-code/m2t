# Spec Delta

## MODIFIED Requirements

### Requirement: Explicit project manifest
`m2t test --manifest <file>` SHALL accept `m2t.test-manifest` version 1 JSON containing a selected file-pattern list and ordered uniquely named groups. It SHALL resolve files relative to the configured Magento root before any group executes, preserve supported PHPUnit filters and resolved configuration, and reject mixed positional selections, unknown fields, unsafe paths and unsupported options with exit 64.

#### Scenario: Project selection runs without copied commands
- **WHEN** a valid manifest selects files and partitions them into two ordered groups
- **THEN** one command resolves and records that selection and runs those groups using the same configuration and filters
- **AND** a safe manifest configuration takes precedence, otherwise the same integration configuration as a direct test is used

#### Scenario: Invalid manifest is not executed
- **WHEN** JSON is malformed, has duplicate keys, an unknown version or field, an empty group, unsupported options or a path escaping the Magento root
- **THEN** the command exits 64 before starting any group and identifies the validation problem without evaluating manifest text

#### Scenario: Root or configured suite changes on resume
- **WHEN** a batch is resumed after the resolved application root or selected integration configuration changes
- **THEN** equivalence verification refuses reuse with exit 78 before launching any child and retains the previous ledger

### Requirement: Private bounded evidence handling
Manifest and batch handling SHALL reject traversal, symlink escape, duplicate or unsafe bundle entries and unbounded parser input; it SHALL never evaluate data. Batch data SHALL be private and metadata SHALL follow existing secret allowlists and runtime-file exclusions. Logs, JUnit and aggregate JUnit SHALL be marked sensitive and not exported automatically.

#### Scenario: Sensitive or malicious input
- **WHEN** a manifest contains shell substitutions, an absolute path, a symlink outside the configured Magento root or a credential-like unsupported field
- **THEN** it is rejected or treated solely as validated data, no command is executed from it, no runtime secret is read and no new secret-bearing metadata is published
