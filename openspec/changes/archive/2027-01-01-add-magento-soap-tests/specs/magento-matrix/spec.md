# Spec Delta

## MODIFIED Requirements

### Requirement: Independent candidate checks
M2T SHALL run eighteen independently retryable GitHub-hosted Linux amd64 jobs on trusted pull requests, main pushes, protected release candidates and manual validation. Each `Magento <line> — <suite> Tests` check MUST exercise the exact candidate CLI and corresponding verified images, with fail-fast disabled. Only proven suites MAY be enabled.

#### Scenario: C1 Complete matrix
- **WHEN** an eligible revision runs
- **THEN** 2.4.7-p10, 2.4.8-p5 and 2.4.9 each execute Unit, Integration, GraphQL, Static, REST and SOAP on separate disposable stores with a common verified candidate catalog built once per unique owned variant in the validation context
- **AND** an operator can reproduce a single check locally without a release, agent or interactive input

#### Scenario: C4 Untrusted code
- **WHEN** a fork, untrusted revision or missing prerequisite prevents trusted execution
- **THEN** no secret, write permission or passing compatibility verdict is granted and a maintainer can validate the reviewed immutable revision through a trusted read-only run

### Requirement: Required compatibility verdict
The stable `Magento compatibility` check SHALL require all eighteen successful jobs with unique matching proof before protected publication or promotion. It MUST fail closed on missing, conflicting, expired or incomplete evidence and preserve independent installed consumer verification and release authorization.

#### Scenario: C2 Partial rerun
- **WHEN** a native assertion fails and that job is retried
- **THEN** peers finish independently and promotion remains blocked until the latest execution passes with fresh proof
- **AND** untouched successes count only within the same trusted run, revision, fixture, matrix and candidate build

#### Scenario: C6 Interrupted or replayed execution
- **WHEN** a newer attempt cancels, skips or loses a cell, or evidence belongs to another run, build or SHA
- **THEN** that evidence cannot satisfy the gate and earlier success cannot mask the loss

#### Scenario: C7 Independent release
- **WHEN** the protected release proceeds after compatibility succeeds
- **THEN** the installed release proof separately verifies its revision, image pair and search result before completion and alias promotion

## ADDED Requirements

### Requirement: Verified SOAP selection
Each `Magento <line> — SOAP Tests` job SHALL initialize its isolated pinned store through the candidate `m2t --worktree <root> init --json`, use only matching required images without runtime overrides and verify observed patch, profile, runtime, active SOAP adapter and fresh native results. It MUST isolate credentials, state and evidence by job and attempt and perform bounded owned cleanup preserving the first failure.

#### Scenario: S1 Native group creation
- **WHEN** the candidate runs `soap` for `Magento\Customer\Api\GroupRepositoryTest::testCreateGroupSoap` with `Magento_Customer::group` on each pin
- **THEN** each job verifies one executed case and four assertions, the sandbox WSDL for `customerGroupRepositoryV1`, the `customerGroupRepositoryV1Save` exchange and the returned non-null ID matching the persisted group with code `Create Group SOAP` and tax class 3

#### Scenario: S2 and S3 Unverified execution
- **WHEN** the WSDL fails, the target is invalid, execution is empty or evidence conflicts with the selected operation or process
- **THEN** the job cannot pass or claim a verified assertion failure

#### Scenario: V3 Mismatched runtime
- **WHEN** one SOAP job observes an incompatible runtime
- **THEN** that job fails with corrective guidance, the other two report independently and the aggregate cannot pass

### Requirement: Evidence-backed SOAP reporting
The README summary and all 16 localized site reports SHALL add SOAP from the shared v1 matrix only after real executions prove the selection on all three pins. Both surfaces MUST preserve the fifteen other results, accessibility, privacy and freshness rules.

#### Scenario: S1 Shared snapshot
- **WHEN** the trusted main snapshot has verified SOAP results
- **THEN** both surfaces agree on per-cell status, patch, revision, UTC date and source run without disclosing private paths, credentials, headers, payloads or raw output

#### Scenario: V3 Partial or stale evidence
- **WHEN** a SOAP job fails, is cancelled, has missing or conflicting evidence or its verified pass reaches seven days
- **THEN** the affected cell shows the applicable non-passing state with no fallback to an earlier success and peers retain their independent results
