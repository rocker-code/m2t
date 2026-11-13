# Spec Delta

## MODIFIED Requirements

### Requirement: Sensitive data handling
Run records SHALL NOT contain credentials, Composer auth contents or paths, environment values outside a documented non-secret allowlist, remote URL user information, raw arbitrary PHPUnit arguments, sensitive selection values or runtime-secret file names. Run directories and files SHALL be private to the host user. Output logs and JUnit content SHALL be flagged sensitive because they are not redacted; the run document itself is private local metadata and SHALL be reviewed before sharing.

#### Scenario: Credentials during vendor build
- **WHEN** a run builds the vendor cache using `$HOME/.composer/auth.json`
- **THEN** neither credential values nor the fixed credential file path appears in `run.json`

#### Scenario: Remote with embedded token
- **WHEN** the origin remote URL contains user information
- **THEN** the record's repository URL omits it

#### Scenario: Directory permissions
- **WHEN** a run directory is created
- **THEN** it is accessible only by the owning user
