# Spec Delta

## ADDED Requirements

### Requirement: Exact project image selection
Init SHALL resolve the selected application's exact Magento profile before Docker acquisition or publication using current local metadata and the current package. It MUST require no additional flags, prompts or host PHP. It SHALL prepare the runner plus the unique union of services for suites with complete inputs after planned writes. It MUST NOT start containers or services, import data, install project dependencies or run tests.

#### Scenario: Selected store and suite availability
- **WHEN** the configured v1 root selects one of several applications or initial discovery uses an explicit root
- **THEN** only that application determines the runner, even with no configured suites
- **AND** integration adds database, search and AMQP; GraphQL adds those services and cache, counting a pending new template as available; unit adds no service

#### Scenario: Rejected selection
- **WHEN** root discovery, explicit inputs, exact version resolution or package verification fails
- **THEN** init reports the cause without downloads, builds, project writes or fallback selection

### Requirement: Verified selective image preparation
Init SHALL inspect immutable identities for linux/amd64, acquire only absent images and verify digest, platform and required labels on reuse and acquisition. A tag alone MUST NOT suffice. Source checkouts SHALL build only missing selected M2T variants with verifiable candidate identity. Preparation MUST preserve unrelated images and keep machine state out of project configuration.

#### Scenario: Cached images and changed requirements
- **WHEN** another checkout needs the same images with the registry offline
- **THEN** init succeeds without pulls or builds and uses independent project files
- **AND** a later branch, lock, package or local image change causes fresh selection and inspection with only missing requirements acquired

#### Scenario: Interruption and mismatch
- **WHEN** a download fails or an observed identity, platform or label conflicts
- **THEN** init fails before publishing files, retains verified images and leaves no active stale selection
- **AND** retry reuses verified progress and never accepts a mismatched image

#### Scenario: Concurrent projects
- **WHEN** worktrees initialize concurrently with overlapping image requirements
- **THEN** each verifies its own selection and serialized acquisition rechecks local availability before downloading or building

## MODIFIED Requirements

### Requirement: Machine-readable configuration result
`init --json` SHALL emit one bounded JSON object on stdout with `version`, `action`, `result`, `magento_root`, `created`, `preserved`, `capabilities`, `exit_code`, `error_code`, `guidance` and additive `runtime`. Paths SHALL be safe project-relative names. Each suite SHALL expose `configured` and `missing` as static findings for its selected paths. Exit status MUST match the result.

#### Scenario: Runtime reporting
- **WHEN** init returns a machine result
- **THEN** `runtime` is null until resolution, then contains `magento`, `profile` and nonnegative integer `pulled`, `built` and `reused` counts of unique verified images, including completed progress on failure
- **AND** success confirms image availability and file findings without claiming running services or passing tests

#### Scenario: Optional GraphQL inputs missing
- **WHEN** unit and integration have their inputs and `db/dump.sql` is absent
- **THEN** successful image preparation permits exit 0, reports the missing dump and GraphQL `configured: false`, and leaves both other suites usable

#### Scenario: Absent distribution files
- **WHEN** a new project has only `dev/tests/unit/phpunit.xml.dist` among the suite inputs
- **THEN** the v1 result reports the existing unit XML in `preserved`, unit configured and missing native paths for the other suites
- **AND** repeating init after those inputs appear refreshes the findings and image selection without creating more files

#### Scenario: Failure in unattended operation
- **WHEN** input is ambiguous, invalid, Docker is unavailable, download or verification fails or a write cannot complete
- **THEN** one failure object reports a distinct stable error code, nonzero status, any completed writes and a safe corrective action without prompts, credentials, input contents or raw subprocess output
- **AND** diagnostics stay on stderr and unknown failures give a safe retry or repair action

#### Scenario: Human output
- **WHEN** init succeeds without machine mode
- **THEN** concise English summaries distinguish cached, downloaded and built images with correct singular and plural forms alongside existing file and capability findings
