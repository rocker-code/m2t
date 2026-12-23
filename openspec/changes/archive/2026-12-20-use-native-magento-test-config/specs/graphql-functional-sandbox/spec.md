# Spec Delta

## MODIFIED Requirements

### Requirement: Automated safe installation
The sandbox SHALL prepare Magento and required application services on its first run using the selected project's GraphQL test configuration. It SHALL generate scoped credentials and effective configuration privately inside the sandbox, use only the project's synthetic key, and reject missing or unsafe inputs before importing unknown data or connecting to external services.

#### Scenario: Fresh consumer installation
- **WHEN** the selected worktree has tracked project settings, synthetic dump, environment template, installation source and functional XML and no valid functional installation
- **THEN** the sandbox prepares its own functional database, configuration, cache/search/queue services, Magento setup and HTTP runtime without host PHP/Composer, generated checkout copies or a manual hosts-file edit
- **AND** the template's fixed test key is used unchanged while database credentials remain specific to this sandbox

#### Scenario: Missing or unsafe project inputs
- **WHEN** the selected configuration is absent, has unresolved effective values, would use unapproved external endpoints or relies on production secrets
- **THEN** preparation fails with a specific diagnostic before using that installation
- **AND** no alternative dump, key, host environment file or unselected XML is used

#### Scenario: Untracked suite inputs
- **WHEN** any of the five selected GraphQL inputs is present but untracked, including a custom XML or installation source
- **THEN** `graphql` exits 78 before Docker or run registration, even if `init --json` reported the files present

### Requirement: Private functional endpoint
Functional GraphQL SHALL use `http://m2t.test:8080/` consistently in the private effective XML, effective installation settings, Magento base URLs, allowed hosts and readiness probe. Only the selected sandbox network SHALL resolve the service for its clients. The test endpoint MUST remain unpublished. The selected source XML MUST remain unchanged.

#### Scenario: Stock source and private execution
- **WHEN** the agent selects Magento's `phpunit_graphql.xml.dist` with its distribution URL placeholder or absent protected constants
- **THEN** the runner applies and verifies the private URL, `TESTS_MAGENTO_INSTALLATION=disabled`, `TESTS_CLEANUP=enabled`, `TESTS_GLOBAL_CONFIG_DIR=../../../app/etc` and a `TESTS_INSTALL_CONFIG_FILE` resolving to the private functional installation file before use
- **AND** no request reaches the placeholder or a development endpoint, and the probe requests `/graphql` on the selected private service

#### Scenario: Ambiguous source or unsafe effective settings
- **WHEN** the selected XML is malformed, declares a DTD, repeats a protected constant or cannot yield the required private settings
- **THEN** preparation fails with a configuration error before those settings can be used for installation, HTTP access or PHPUnit
- **AND** no fallback XML is selected and no readiness is claimed

#### Scenario: Two jobs share a hostname
- **WHEN** two sandbox IDs run concurrently
- **THEN** each request reaches its own installation, neither endpoint is published to the host and neither job can select the other's database
