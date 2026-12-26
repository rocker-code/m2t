# Spec Delta

## MODIFIED Requirements

### Requirement: Versioned project settings
Init SHALL produce `.m2t/config.json` with integer `version: 1`, the selected `magento_root` and every `unit`, `integration` and `graphql` path explicitly populated, even for absent suites. Omitted optional values SHALL resolve to the same native defaults. Configuration MUST be data only. Invalid versions, duplicate or unknown fields, invalid types and unsafe paths SHALL be rejected before using the inputs.

#### Scenario: Defaults and overrides
- **WHEN** a version 1 configuration supplies only the settings that differ
- **THEN** `magento_root` defaults to `src`, PHPUnit and installation paths resolve from their suite directories under the Magento root, and GraphQL `dump` and `env_template` resolve from the project root with defaults `db/dump.sql` and `.m2t/templates/env.php.template`
- **AND** selecting `.` or a nested application changes suite locations without moving the dump or template

#### Scenario: Explicit native defaults
- **WHEN** a project initializes without custom XML selections
- **THEN** `unit.phpunit` and `integration.phpunit` both contain `phpunit.xml.dist` and `integration.install_config` contains `etc/install-config-mysql.php.dist`
- **AND** `graphql.phpunit` contains `phpunit_graphql.xml.dist`, `graphql.install_config` contains `config/install-config-mysql.php.dist` and both project-relative GraphQL paths are explicitly recorded
- **AND** resolving omitted suite fields yields the same values even if files with former M2T names exist

#### Scenario: Untrusted paths
- **WHEN** a Magento or test suite field or selected input would access an excluded runtime file, symlink, device, absolute path or location outside its permitted directory
- **THEN** the command rejects it without reading that target, modifying it or falling back to another configuration

#### Scenario: Git settings coexist with tests
- **WHEN** a valid v1 document contains a `git` section with an external Composer directory permitted for `m2t git`
- **THEN** init and suite selection accept the recognized `git` settings without accessing external Git mount inputs, and init preserves the existing document
- **AND** an installation using a v1 document without `git` retains the same suite defaults
