# Spec Delta

## ADDED Requirements

### Requirement: Batch clock failure respects mandatory evidence
Batch creation, verification rendering and finalization SHALL require successful valid UTC clock reads before assigning or publishing timestamps. A clock failure SHALL follow existing mandatory-evidence failure handling, not run-telemetry fail-open success. It SHALL preserve the first nonzero child status and applicable interruption precedence; absent an earlier failure it SHALL return 69. Existing schemas, states and retained evidence SHALL remain unchanged.

#### Scenario: Initial clock or publication read fails
- **WHEN** a required UTC read fails during initial batch creation or publication
- **THEN** the batch exits 69 without launching a child or publishing empty or fabricated verification timestamps

#### Scenario: Final clock read fails after a passing child
- **WHEN** the child exits 0 but a required finish or verification read fails during finalization
- **THEN** the batch exits 69 and does not publish a newly passed terminal root or successful final-attempt record, even if a later clock read recovers

#### Scenario: Final clock failure does not erase prior failure or interruption
- **WHEN** a required UTC read fails during finalization after child exit 76 or an applicable controlled interruption 130
- **THEN** the existing status precedence preserves 76 or 130 respectively, reports unavailable completion evidence and never replaces that status with 0 or 69

### Requirement: Batch queries and renderers guard verification reads
Batch renderers SHALL explicitly obtain a successful valid verification timestamp before emitting JSON, and return failure on unavailable clock evidence. Batch queries SHALL exit 1 on required clock failure, without claiming a fresh verified result using an empty, stale or invented timestamp. Rendering-command success or shell errexit SHALL NOT substitute for checking the clock read.

#### Scenario: Renderer clock failure inside publication
- **WHEN** the UTC verification read fails inside a renderer invoked by batch publication
- **THEN** the renderer fails before emitting JSON and publication propagates the failure through the existing evidence boundary rather than publishing an empty verification timestamp

#### Scenario: Human or JSON query clock failure
- **WHEN** a required UTC verification read fails during a batch query in human-readable or JSON mode
- **THEN** the query exits 1 without a claimed fresh verified result or successful document containing an empty timestamp
