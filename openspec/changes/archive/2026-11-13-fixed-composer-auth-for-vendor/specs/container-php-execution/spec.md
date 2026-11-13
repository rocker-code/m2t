# Spec Delta

## MODIFIED Requirements

### Requirement: Credentials and runtime access boundary
Composer credentials SHALL be available only to dependency preparation, sourced exclusively from the executor's validated `$HOME/.composer/auth.json` when vendor is required, not inherited by the executed tool. `exec` SHALL NOT separately mount host HOME, credential files, Docker socket or incidental Git metadata. Known host runtime files SHALL not be copied into isolated execution; `--write` intentionally exposes project files, including secrets present in that project, and `--git` widens authority to Git metadata. The CLI SHALL document these limits.

#### Scenario: Private install versus executed environment
- **WHEN** locked-project vendor preparation uses the fixed global credential file and the tool then prints its environment
- **THEN** the tool environment contains neither Composer credential value nor credential file path; no host HOME, auth mount or Docker socket is present

#### Scenario: Known runtime exclusions
- **WHEN** a project contains protected Magento runtime files matching the existing snapshot exclusion catalog
- **THEN** isolated copy and dependency preparation do not read or expose those files; an explicitly writable source mount is documented as access to the consumer project, not presented as a secret sandbox

#### Scenario: Root Composer layout with protected runtime files
- **WHEN** `composer.json` is at the project root and root `auth.json` and `app/etc/env.php` are unreadable, with readable `app/etc/env.php.template` and other versioned templates
- **THEN** isolated source preparation and vendor preparation do not read or copy either secret, reach the tool successfully, and preserve the templates in the isolated source and dependency-build copy

#### Scenario: src or configured subdirectory layout with protected runtime files
- **WHEN** Composer is in `src/` or a configured project subdirectory and its `auth.json` and `app/etc/env.php` are unreadable
- **THEN** those files and the project-root `.env` and `auth.json` are excluded from isolated source and vendor preparation; versioned templates in the selected Composer directory remain available
