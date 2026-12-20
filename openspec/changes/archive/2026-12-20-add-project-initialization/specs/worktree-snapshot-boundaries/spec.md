# Spec Delta

## MODIFIED Requirements

### Requirement: Host runtime files are never read by preparation
Vendor build and test snapshots SHALL exclude project-root `.env` and `auth.json` and, relative to the selected Magento root, `app/etc/env.php`, `auth.json`, `.env`, `nginx.conf`, `dev/tests/integration/etc/install-config-mysql.php` and `dev/tests/api-functional/config/install-config-mysql.php`. They SHALL NOT read or copy these files. Their mode, owner and presence SHALL NOT affect any phase.

#### Scenario: Protected runtime files with readable inputs
- **WHEN** the worktree has `app/etc/env.php` and `nginx.conf` under its Magento root in mode 600, owned by another user, and all required inputs are readable
- **THEN** the vendor build completes and writes its completion marker, and the integration and GraphQL snapshots complete, so the run reaches PHPUnit

#### Scenario: Excluded files are absent from every output
- **WHEN** any listed runtime file exists and a phase completes for `src`, `.` or a nested application
- **THEN** the file is absent from the vendor cache entry and instance snapshot, and phase output and logs omit its content

#### Scenario: Selected root changes
- **WHEN** an initialized worktree switches application roots
- **THEN** stale runtime copies cannot become visible at the previous or new location, and paths in a different application cannot supply the selected configuration

### Requirement: Versioned inputs are preserved
Every worktree entry within the selected copy scope outside the runtime catalog and other exclusions (`vendor`, `generated`, `var`, integration `tmp`, `.git`, and integration's separately deployed `app/code/Magento`) SHALL be copied unchanged. This includes versioned templates, `*.dist`, `*.sample`, `app/etc/config.php` and files needed by project Composer scripts or plugins.

#### Scenario: Composer script reads a versioned file
- **WHEN** `composer install` runs a root script or plugin that reads a versioned file under the configured Magento root
- **THEN** the vendor build finds that file with its versioned content and installation succeeds

#### Scenario: Templates remain available to sandbox generators
- **WHEN** GraphQL synchronizes an initialized checkout with a project-level test template and a suite-relative installation derivative
- **THEN** those selected inputs reach the isolated generators and only those generators produce the sandbox's effective `env.php` and installation settings
- **AND** dependency preparation and other test scopes do not acquire GraphQL credentials
