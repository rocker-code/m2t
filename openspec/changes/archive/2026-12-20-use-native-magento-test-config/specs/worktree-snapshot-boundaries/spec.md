# Spec Delta

## MODIFIED Requirements

### Requirement: Versioned inputs are preserved
Every worktree entry within the selected copy scope outside the runtime catalog and other exclusions (`vendor`, `generated`, `var`, integration `tmp`, `.git`, and integration's separately deployed `app/code/Magento`) SHALL be copied unchanged. This includes versioned templates, selected suite sources, `*.dist`, `*.sample`, `app/etc/config.php` and files needed by project Composer scripts or plugins.

#### Scenario: Composer script reads a versioned file
- **WHEN** `composer install` runs a root script or plugin that reads a versioned file under the configured Magento root
- **THEN** the vendor build finds that file with its versioned content and installation succeeds

#### Scenario: Templates remain available to sandbox generators
- **WHEN** GraphQL synchronizes an initialized checkout with a project-level test template and suite-relative native or custom installation and XML sources
- **THEN** those selected inputs reach the isolated generators and only those generators produce the sandbox's effective `env.php`, XML and installation settings
- **AND** dependency preparation and other test scopes do not acquire GraphQL credentials

#### Scenario: Source changes during synchronization
- **WHEN** a unit, integration or GraphQL snapshot contains project settings, selected XML or an applicable installation source differing from the validated selection
- **THEN** the run rejects that snapshot before using the changed inputs, without publishing reusable evidence for the mismatched selection or altering the worktree
