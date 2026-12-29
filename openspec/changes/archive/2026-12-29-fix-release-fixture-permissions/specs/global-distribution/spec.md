# Spec Delta

## MODIFIED Requirements

### Requirement: Recoverable installed consumer verification
After immutable publication a read-only consumer SHALL use the official installer and installed CLI against `rocker-code/m2t-magento-fixture` at the configured full revision. The non-root runner SHALL have read-only access to the tracked project inputs while the host checkout stays private and Git metadata and fetch credentials remain inaccessible to the runner. Completion SHALL require verified GraphQL search results and the live Minimum digest for this candidate and attempt.

#### Scenario: Private checkout with a distinct runner identity
- **WHEN** the installed CLI starts GraphQL verification under a different user from the checkout owner
- **THEN** the runner can traverse the mounted project and read its configuration and nested inputs during revalidation
- **AND** the runner cannot write the project or read its Git metadata or fetch credentials, and unrelated host users cannot traverse the private parent

#### Scenario: Failed proof and recovery
- **WHEN** proof fails after immutable publication
- **THEN** channels and release completion remain pending and an authorized retry of the original tag run reuses verified original bytes and matching immutable coordinates, repeating proof

#### Scenario: Partial publication
- **WHEN** a retry encounters interrupted delivery
- **THEN** it verifies existing effects, resumes only missing authorized writes and never replaces immutable coordinates, duplicates assets or rolls channels back
