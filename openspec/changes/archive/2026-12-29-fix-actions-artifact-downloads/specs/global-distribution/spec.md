# Spec Delta

## ADDED Requirements

### Requirement: Authenticated release downloads
Release jobs SHALL negotiate downloads by GitHub endpoint, authenticate only the initial API request, keep signed URLs private and close download responses. Metadata reads SHALL retain JSON decoding and reject unexpected pagination.

#### Scenario: Original Actions archives
- **WHEN** publication recovers package and images, or consumer verification or completion recovers the package, including on an authorized retry
- **THEN** the first GET to `actions/artifacts/{id}/zip` uses the original producer's ID for that role and a GitHub API media type, never `application/octet-stream`
- **AND** the job follows the 302 without forwarding Authorization and streams the ZIP in bounded chunks to recover the exact encrypted payload

#### Scenario: Invalid recovery
- **WHEN** the build or live artifact identity fails verification, the artifact is missing or expired, the download fails, or the ZIP, member or ciphertext fails validation
- **THEN** the job stops before using that payload or making any further publication write, without rebuilding or substituting artifacts

#### Scenario: Existing Release assets
- **WHEN** completion checks an existing draft or published asset via `releases/assets/{id}`
- **THEN** it requests `application/octet-stream` and compares the exact bytes returned directly (200) or after a redirect (302) without forwarding Authorization to storage
- **AND** matching assets are reused and conflicting assets stop further writes without replacement
