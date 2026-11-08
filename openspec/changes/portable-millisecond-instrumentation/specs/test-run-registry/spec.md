# Spec Delta

## ADDED Requirements

### Requirement: Correct millisecond registry clock evidence
Registry UTC timestamps and epoch-derived durations SHALL preserve fractional leading zeros and consistently truncate sub-millisecond digits. Published run and inherited batch timestamps SHALL retain their existing UTC millisecond format. Run and batch v1 fields, states, fingerprint inputs and liveness proofs SHALL remain unchanged; a timestamp or duration SHALL NOT prove activity or success.

#### Scenario: Leading-zero UTC fraction
- **WHEN** a registry or batch timestamp observes epoch 1794168367.070999999
- **THEN** the published value is `2026-11-08T20:06:07.070Z`, not `.700Z`, with its existing field type and schema version

#### Scenario: Numeric registry interval
- **WHEN** an existing run-duration or fingerprint-capture interval observes 1794168367.070 then 1794168367.426
- **THEN** the interval is 356 integer milliseconds and identity/state decisions do not change

### Requirement: Registry clock failure preserves evidence boundaries
A genuinely backwards registry duration SHALL retain its signed integer delta, never zero or an absolute value. An unreadable or malformed registry clock SHALL use existing telemetry failure handling without publishing fabricated timestamps or numeric fields. Telemetry failure SHALL warn without raw clock output and SHALL NOT change command status, streams, cleanup or liveness evidence.

#### Scenario: Backwards registry duration
- **WHEN** an epoch-derived registry interval observes 1794168367.426 then 1794168367.070
- **THEN** the delta is -356 milliseconds, not a valid performance sample, while the witnessed functional result remains distinct

#### Scenario: Unreadable clock during publication
- **WHEN** a required clock read fails or is malformed during registry initialization, update or finalization
- **THEN** that operation follows existing warn-and-unavailable behavior rather than publishing an empty or invented timestamp, invalid JSON or a fabricated duration, and the original command result remains authoritative

#### Scenario: Existing consumers
- **WHEN** valid-clock run and batch documents and their artifacts are queried, exported, verified or reused by existing consumers
- **THEN** v1 validation, integrity, equivalent-input checks, process identity and artifact attribution remain compatible without migrating old records
