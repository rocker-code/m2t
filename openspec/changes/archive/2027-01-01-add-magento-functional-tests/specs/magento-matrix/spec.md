# Spec Delta

## MODIFIED Requirements

### Requirement: Independent candidate checks
M2T SHALL run 21 independently retryable GitHub-hosted Linux amd64 jobs on trusted pull requests, main pushes, protected release candidates and manual validation. Each `Magento <line> — <suite> Tests` check MUST exercise the exact candidate CLI and corresponding verified images, with fail-fast disabled. Only proven suites MAY be enabled.

#### Scenario: C1 Complete matrix
- **WHEN** an eligible revision runs
- **THEN** 2.4.7-p10, 2.4.8-p5 and 2.4.9 each execute Unit, Integration, GraphQL, Static, REST, SOAP and Functional on separate disposable stores with a common verified candidate catalog built once per unique owned variant in the validation context
- **AND** an operator can reproduce a single check locally without a release, agent or interactive input

#### Scenario: C4 Untrusted code
- **WHEN** a fork, untrusted revision or missing prerequisite prevents trusted execution
- **THEN** no secret, write permission or passing compatibility verdict is granted and a maintainer can validate the reviewed immutable revision through a trusted read-only run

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

## ADDED Requirements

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
