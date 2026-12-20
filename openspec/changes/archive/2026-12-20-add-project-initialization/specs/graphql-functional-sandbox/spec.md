# Spec Delta

## MODIFIED Requirements

### Requirement: Automated safe installation
The sandbox SHALL prepare Magento and required application services on its first run using the selected project's GraphQL test configuration. It SHALL generate scoped credentials and effective configuration privately inside the sandbox, use only the project's synthetic key, and reject missing or unsafe inputs before importing unknown data or connecting to external services.

#### Scenario: Fresh consumer installation
- **WHEN** the selected worktree has the versioned test dump, environment template, installation derivative and functional XML and no valid functional installation
- **THEN** the sandbox prepares its own functional database, configuration, cache/search/queue services, Magento setup and HTTP runtime without host PHP/Composer or a manual hosts-file edit
- **AND** the template's fixed test key is used unchanged while database credentials remain specific to this sandbox

#### Scenario: Missing or unsafe project inputs
- **WHEN** the selected configuration is absent, has unresolved values, references unapproved external endpoints or relies on production secrets
- **THEN** preparation fails with a specific diagnostic before using that installation
- **AND** no alternative dump, key, host environment file or unselected XML is used

## ADDED Requirements

### Requirement: Private functional endpoint
Functional GraphQL SHALL use `http://m2t.test:8080/` consistently in the generated XML, effective installation settings, Magento base URLs, allowed hosts and readiness probe. Only the selected sandbox network SHALL resolve the service for its clients. The test endpoint MUST remain unpublished.

#### Scenario: Stock source and private execution
- **WHEN** init derives the functional XML from Magento's distribution placeholder and the agent runs GraphQL
- **THEN** the original XML remains untouched and the runner verifies the isolated endpoint, installation policy and cleanup before PHPUnit
- **AND** the probe requests `/graphql` on the selected private service and requires a valid GraphQL response

#### Scenario: Two jobs share a hostname
- **WHEN** two sandbox IDs run concurrently
- **THEN** each request reaches its own installation, neither endpoint is published to the host and neither job can select the other's database

### Requirement: Configured baseline inputs
GraphQL SHALL validate the selected paths and content of the dump, environment template, installation settings and application root before reusing prepared state. Existing baseline integrity, index policy and recovery checks MUST still pass. A change to test selection alone SHALL NOT trigger database import.

#### Scenario: Different fixture outside the original directory
- **WHEN** the configured dump changes location or bytes, the fixed key changes in the reviewed template, or the installed endpoint policy changes
- **THEN** stale installation evidence is rejected and the selected sandbox safely prepares the new inputs or gives scoped recovery guidance before serving tests

#### Scenario: Failure with incompatible data
- **WHEN** the supplied test data fails preparation or readiness checks
- **THEN** the sandbox withholds readiness, reports the failing phase and never substitutes a key or consults development settings
