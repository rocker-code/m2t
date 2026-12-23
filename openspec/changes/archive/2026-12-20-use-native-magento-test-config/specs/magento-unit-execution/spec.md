# Spec Delta

## MODIFIED Requirements

### Requirement: Magento unit command and selection
`m2t unit` SHALL resolve the selected initialized worktree, accept one or more files or directories relative to its Magento root and run those tests with the project's unit configuration, defaulting to `dev/tests/unit/phpunit.xml.dist`. It SHALL accept an explicitly requested safe unit configuration and pass supported PHPUnit options and their values as argv without shell evaluation.

#### Scenario: Run a real class from any subdirectory
- **WHEN** the operator invokes `m2t unit app/code/Vendor/Module/Test/Unit/Model/OrderTest.php` from a subdirectory of that Magento worktree
- **THEN** the matching class runs under the Magento unit bootstrap with the configured unit XML, without requiring host PHP or manual mounts

#### Scenario: Explicit worktree, configuration and filter
- **WHEN** the operator invokes `m2t --worktree <other-worktree> unit --config <unit-configuration> app/code/Vendor/Module/Test/Unit --filter <method>`
- **THEN** selection, configuration and filter refer to that worktree's snapshot, the XML resolves under its unit suite and the filter value reaches PHPUnit unchanged
- **AND** the override leaves the configured path and all checkout files unchanged

#### Scenario: Missing or invalid selection
- **WHEN** a test path is missing, outside the configured Magento root, matches no files or the requested unit configuration is absent
- **THEN** the command fails with an actionable selection/configuration diagnostic and does not report test success

#### Scenario: Unit suite only
- **WHEN** an initialized root or nested installation has only the native unit test inputs
- **THEN** `unit` runs without generated suite files, integration templates, a GraphQL template or dump, or application services
