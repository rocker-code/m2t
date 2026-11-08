# benchmark-performance-budget Specification

## Purpose
Applies a pragmatic versioned performance limit to the existing fixed M2T benchmark while preserving functional failure attribution, invalid-measurement rejection, artifacts and cleanup on the current best-effort hosted runner.

## Requirements

### Requirement: Explicit versioned operational policy
The benchmark SHALL load its scenario, metric, limit and supported configuration from versioned policy. The initial policy SHALL limit the existing repeat PHPUnit phase to 30 seconds, inclusive. Documentation SHALL identify the three existing reference runs and justify margin from their observed values, explicitly as a mixed-hardware operational reference rather than statistical calibration.

#### Scenario: Initial reference and adjustable limit
- **WHEN** the initial policy is inspected
- **THEN** it identifies repeat PHPUnit values 19.170, 22.565 and 21.249 seconds, maximum 22.565 and span 3.395, with initial limit 30 seconds justified by maximum plus span rounded upward to the next 5-second boundary
- **AND** future adjustments require a versioned policy edit and rationale rather than an implicit fallback, automatic tuning or hidden environment override

### Requirement: Only valid fixed-scenario measurements are compared
The guard SHALL compare only the single repeat PHPUnit phase after both first and repeat commands and required reports are valid for the configured scenario/fixture/OPcache. Missing, malformed, non-finite, negative, duplicate or incomplete required timing evidence SHALL be rejected. A different supported-workload configuration SHALL be reported as a configuration error, never silently compared or passed.

#### Scenario: Missing or invalid evidence
- **WHEN** either command lacks a required phase, produces an invalid duration or phase status, fails bootstrap/cleanup/OPcache validation, or lacks complete passing scenario results
- **THEN** the guard does not issue a performance pass or regression and the wrapper fails explicitly with available evidence retained

#### Scenario: Wrong fixture or mode
- **WHEN** the actual fixture revision, scenario content or measured OPcache mode differs from policy
- **THEN** the wrapper reports a configuration or measurement error without attributing a time regression

### Requirement: Inclusive threshold with no overlapping duration sums
A valid repeat PHPUnit time less than or equal to the configured limit SHALL pass the performance control. A greater time SHALL fail it and the benchmark job. The guard SHALL use the emitted phase value, not command total, first PHPUnit, bootstrap, JUnit time or a sum of overlapping durations. Precision SHALL NOT be rounded before comparison.

#### Scenario: Below and exactly at limit
- **WHEN** a complete valid benchmark emits repeat PHPUnit 29.999 or 30.000 seconds under the initial policy
- **THEN** performance passes and the wrapper exits successfully

#### Scenario: Above limit despite fast diagnostic phases
- **WHEN** a complete valid benchmark emits repeat PHPUnit 30.001 seconds while another reported diagnostic duration is smaller
- **THEN** performance fails, the wrapper exits unsuccessfully and the summary explains the 0.001-second excess

### Requirement: Failure precedence and classification
Functional or infrastructure command failure SHALL take precedence over performance evaluation, with exact child statuses retained. Invalid configuration or measurement SHALL NOT be classified as a slowdown. Unknown failure attribution SHALL remain explicit rather than guessed. Successful tests with an excessive valid metric SHALL be classified as performance regression, not functional failure.

#### Scenario: Failing child and excessive or broken timing together
- **WHEN** a child returns nonzero and timings are excessive, malformed or unavailable
- **THEN** its original status remains recorded and command failure is primary, no performance verdict is issued, and any report error is secondary evidence

#### Scenario: Reports fail after passing tests
- **WHEN** tests pass but required report export, parsing or validation fails
- **THEN** the wrapper is unsuccessful for infrastructure or measurement reasons and never reports performance passed

### Requirement: Actionable budget evidence
The benchmark SHALL emit machine-readable budget evidence and a summary identifying outcome/reason, scenario, metric, policy version, observed seconds, limit and signed observed-minus-limit difference when valid. It SHALL include available source/configuration/runner identity and a best-effort variability warning. Unavailable values SHALL remain null or explicitly unavailable, never zero-valued success.

#### Scenario: Valid regression report
- **WHEN** repeat PHPUnit is 31 seconds under a 30-second policy
- **THEN** the result identifies performance regression, 31 measured, 30 limit, +1 second difference, the fixed scenario and available runner/configuration

#### Scenario: Incomplete execution report
- **WHEN** preparation fails before a valid repeat measurement exists
- **THEN** budget evidence explains the failure with no invented observed time, difference, repeat result or performance pass

### Requirement: Failure artifacts and cleanup remain available
Guard/report failures SHALL retain available native logs, JUnit, raw TSV, bootstrap and metadata/results, plus partial budget evidence and summary. Existing always-run artifact upload and instance cleanup SHALL remain independent of guard success. Runtime exit semantics, isolation, cleanup policy, OPcache defaults and run/batch schemas SHALL remain unchanged.

#### Scenario: Guard fails after measurement
- **WHEN** the guard rejects an above-limit metric or encounters an evaluator error
- **THEN** the job is unsuccessful, existing upload and cleanup are still attempted, and raw evidence is preserved rather than rewritten to pass

#### Scenario: Preparation fails early
- **WHEN** preparation or initial metadata acquisition fails after an output directory can be created
- **THEN** partial results, summary and budget outcome explain the error and cleanup/upload do not depend on a complete measurement

### Requirement: Best-effort scope without additional collection
The guard SHALL work on the existing benchmark runner using available identity, without requiring exact CPU/service identities, hardware cohorts, identical allocations or new samples. Historical reports SHALL remain unchanged and their calibration limitations disclosed. This change SHALL NOT add jobs, dispatch benchmarks, change billing/add-ons or alter the tested application's pipeline.

#### Scenario: Mixed hardware reference accepted operationally
- **WHEN** the initial version uses the existing AMD and Intel observations
- **THEN** it describes an exploratory operational reference, applies one versioned limit independent of CPU type, and makes no P95/P99, confidence or false-positive guarantee
