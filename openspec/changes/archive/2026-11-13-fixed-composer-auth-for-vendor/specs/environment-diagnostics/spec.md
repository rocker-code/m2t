# Spec Delta

## MODIFIED Requirements

### Requirement: Prerequisite and credential diagnosis
Doctor SHALL distinguish CLI reachability, Docker executable, Compose v2, daemon reachability, selected runner-image source/local availability and applicable fixed-HOME Composer credential availability; it SHALL never read, print, hash or transmit credential contents. It SHALL ignore `COMPOSER_AUTH`, `M2T_COMPOSER_AUTH_FILE` and alternate Composer/XDG paths as credential sources. File presence/readability SHALL be reported as an observation, not proof of JSON validity or Composer access. Doctor SHALL not require Python 3 or prepare vendor. Missing local image alone SHALL NOT trigger a pull/build or imply private-registry authentication failure.

#### Scenario: Docker unavailable
- **WHEN** Docker, Compose v2 or the daemon is unavailable
- **THEN** doctor identifies the failed prerequisite, recommends a safe concrete action and marks Docker-dependent checks unavailable rather than healthy or empty

#### Scenario: Image not cached
- **WHEN** the configured or locally derived runner-image reference is not present locally
- **THEN** doctor reports local image unavailability and its source category without printing the reference, and advises the normal image setup path without attempting a pull, build or registry authentication

#### Scenario: Credential availability
- **WHEN** a Magento project is selected and `$HOME/.composer/auth.json` is a regular readable file, absent/unreadable, or only legacy override/alternate paths are supplied
- **THEN** doctor reports fixed-file presence only for the readable candidate, otherwise a safe warning to configure the fixed HOME file; it never opens/parses the file, claims validity or reports a legacy source as available
