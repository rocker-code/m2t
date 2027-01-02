# magento-matrix Specification

## Purpose
Verify the candidate CLI and images against pinned Magento stores and require complete, attributable native test results before promotion.

## Requirements

### Requirement: Independent candidate checks
M2T SHALL run 21 independently retryable GitHub-hosted Linux amd64 jobs on trusted pull requests, main pushes, protected release candidates and manual validation. Each `Magento <line> — <suite> Tests` check MUST exercise the exact candidate CLI and corresponding verified images, with fail-fast disabled. Only proven suites MAY be enabled.

#### Scenario: C1 Complete matrix
- **WHEN** an eligible revision runs
- **THEN** 2.4.7-p10, 2.4.8-p5 and 2.4.9 each execute Unit, Integration, GraphQL, Static, REST, SOAP and Functional on separate disposable stores with a common verified candidate catalog built once per unique owned variant in the validation context
- **AND** an operator can reproduce a single check locally without a release, agent or interactive input

#### Scenario: C4 Untrusted code
- **WHEN** a fork, untrusted revision or missing prerequisite prevents trusted execution
- **THEN** no secret, write permission or passing compatibility verdict is granted and a maintainer can validate the reviewed immutable revision through a trusted read-only run

### Requirement: Verified native outcomes
Each check SHALL verify the public fixture revision and matching source, lock, template and dump selection, initialize through `m2t --worktree <root> init --json` without runtime overrides, and verify the exact resolved patch, profile and image identities. Success MUST require successful completion, correct observed runtime and fresh job-owned evidence matching the selected native cases and assertions.

#### Scenario: C1 Representative execution
- **WHEN** the candidate runs `unit`, `test` or `graphql` with its selected path, filter and JUnit destination
- **THEN** Unit verifies website ID 2 without services, Integration exercises all three store loads on its own schema, or GraphQL verifies products, filters and aggregations against its own seeded searchable catalog
- **AND** each job isolates state, credentials, reports and caches by run, job and attempt and performs bounded always-run owned cleanup preserving the original failure

#### Scenario: S1 Verified Static selection
- **WHEN** the candidate runs `static` on `app/code/Magento/Store/Model/StoreDimensionProvider.php` in each pinned store
- **THEN** each job independently verifies the selected file and `Magento\Test\Php\LiveCodeTest::testStrictTypes` with one case, one assertion and runner-only execution
- **AND** each job isolates state, credentials, reports and caches by run, job and attempt and performs bounded always-run owned cleanup preserving the original failure

#### Scenario: R1 Verified REST selection
- **WHEN** the candidate runs `rest` for `Magento\Customer\Api\GroupRepositoryTest::testCreateGroupDuplicateGroupRest` with `Magento_Customer::group` on each pinned store
- **THEN** each job verifies the active REST adapter, native identity, one executed case and six assertions including the observed HTTP 400 and decoded JSON `message` of `Customer Group already exists.` from the same duplicate submission
- **AND** each job uses only its required variants, isolates state, credentials, reports and caches by run, job and attempt and performs bounded always-run owned cleanup preserving the original failure

#### Scenario: R2 Wrong expected JSON field
- **WHEN** a controlled disposable copy changes only the expected REST message and runs through the same CLI and cell verification
- **THEN** the native assertion failure and nonzero status fail that cell with matching evidence, and the control cannot establish compatibility

#### Scenario: C3 Invalid evidence
- **WHEN** the process fails or the report is absent, stale, malformed, empty, skipped, incomplete, duplicated, mismatched or contradicts the execution or assertion outcome
- **THEN** the cell cannot pass and reports a bounded safe reason

#### Scenario: C5 Wrong inputs
- **WHEN** the store, selection, candidate or runner differs from the expected row
- **THEN** the check rejects it before testing and peers can continue

#### Scenario: V3 Wrong observed runtime
- **WHEN** one Static or REST job observes a mismatched runtime
- **THEN** that check fails with actionable runtime guidance, the other two jobs for that suite can report independently and the mismatched result cannot show Passed

### Requirement: Required compatibility verdict
The stable `Magento compatibility` check SHALL require all 21 successful jobs with unique matching proof before protected publication or promotion. It MUST fail closed on missing, conflicting, expired or incomplete evidence and preserve independent installed consumer verification and release authorization.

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

### Requirement: Safe reporting contract
M2T SHALL provide a bounded versioned result for each check through read-only Actions evidence. Consumers MUST be able to validate repository, workflow, event, revision, fixture, build, run, producing attempt, suite, exact patch, observed runtime, UTC timestamp, count, status and canonical source link without trusting arbitrary artifact text.

#### Scenario: C6 Partial main results
- **WHEN** a consumer reads one trusted main run with failed, running, cancelled or absent jobs
- **THEN** those states remain distinguishable from verified passes and from each other even if a job could not upload evidence
- **AND** no raw test output, paths, private fixture inputs or credentials are published

### Requirement: Evidence-backed Static reporting
The README summary and all localized site reports SHALL add Static from the shared v1 matrix only after real executions establish the selection on all three pinned versions. They MUST apply the existing main snapshot, per-cell verification and freshness rules to Static.

#### Scenario: S1 Same source on both surfaces
- **WHEN** a trusted main run supplies verified Static results for three lines
- **THEN** both surfaces show the same Static outcomes, patches and source alongside the nine baseline results without exposing paths or private output

#### Scenario: V3 Incomplete snapshot
- **WHEN** a Static job lacks matching proof, has expired evidence or its verified success reaches seven days
- **THEN** both surfaces withhold Passed for that cell, preserve independent peer results and display the applicable unavailable or stale state

### Requirement: Evidence-backed REST reporting
The README summary and all 16 localized site reports SHALL add REST from the shared v1 matrix only after real executions establish the selection on all three pinned patches. Both surfaces MUST preserve the other twelve results and the existing trusted main snapshot, accessibility, privacy and freshness rules.

#### Scenario: R1 Read the same evidence
- **WHEN** a trusted main run supplies current verified REST results
- **THEN** both surfaces show the same outcomes, exact patches, date and source with no raw diagnostics, private paths or payloads

#### Scenario: V3 Partial or stale snapshot
- **WHEN** a REST result fails, lacks current matching proof or reaches the seven-day freshness limit
- **THEN** that cell displays its applicable failure, unavailable or stale state without a passing indication or fallback to an earlier attempt
- **AND** peers retain their independently verified states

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

### Requirement: Verified Functional selection
Each `Magento <line> — Functional Tests` job SHALL run candidate `m2t --worktree <root> init --json` on its own pinned fixture and verify the selected patch, profile, runtime, locked tools, required images and browser pair without overrides or unrelated variants. State, capture, evidence and bounded always-run cleanup MUST be scoped to the job and attempt.

#### Scenario: F1 Verified journey
- **WHEN** the candidate runs `functional M2tStorefrontProductTest` on each pin
- **THEN** each job independently verifies generation and execution of that test, the search result click, visible product SKU, one native case, exact proven assertion count for that pin and completed disposal
- **AND** the shared v1 result binds the Functional target, locked tool versions, browser digest, image identity and observed browser and driver versions to the current attempt without publishing private details

#### Scenario: F2 and F3 Missing proof
- **WHEN** browser readiness fails, an assertion fails, the selection is invalid, evidence is empty or contradictory, or cleanup fails
- **THEN** that check fails and distinguishes verified assertion failure from infrastructure or evidence errors

#### Scenario: V3 Runtime mismatch
- **WHEN** one Functional check observes a different runtime, image, browser, driver or framework
- **THEN** that check fails with an actionable reason, both peers can report independently and promotion remains blocked

### Requirement: Evidence-backed Functional reporting
The README summary and all 16 localized site reports SHALL add Functional from the shared v1 matrix only after real execution proves the selection on all three pins. Both surfaces MUST preserve the other eighteen results, accessibility, privacy and freshness rules.

#### Scenario: F1 Shared snapshot
- **WHEN** the trusted main snapshot contains verified Functional results
- **THEN** both surfaces agree on per-cell status, patch, revision, UTC date and source without raw test or browser output

#### Scenario: V3 Partial or stale results
- **WHEN** a Functional job fails, is cancelled, lacks matching proof or its verified success reaches seven days
- **THEN** that cell shows the applicable non-passing state without falling back to older proof and independently verified peers retain their results
