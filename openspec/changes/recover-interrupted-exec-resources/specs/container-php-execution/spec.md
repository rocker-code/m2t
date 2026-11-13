# Spec Delta

## ADDED Requirements

### Requirement: Safe recovery of disposable exec resources
`m2t exec` SHALL make a bounded attempt to recover previously interrupted, verifiably owned disposable exec volumes. It MUST NOT delete a volume on name/prefix alone or remove a cache, an active or possibly used resource, or a legacy volume whose provenance cannot be established. Uncertain and failed decisions SHALL be diagnosable without exposing secrets.

#### Scenario: Proven orphan after abrupt termination
- **WHEN** an earlier exec ends abruptly after creating a proven-owned disposable volume, its invocation is no longer active, the safety grace period has elapsed, and no container references it
- **THEN** a later exec removes that volume within a bounded recovery pass and reports the recovery without requiring manual Docker commands

#### Scenario: Concurrent execution or referenced container
- **WHEN** another invocation is active, or a running or stopped container still references its volume
- **THEN** recovery preserves the volume and does not interfere with the other invocation

#### Scenario: Legacy or ambiguous volume
- **WHEN** a volume has a similar name or an old exec label but lacks trustworthy ownership evidence, or its status cannot be checked
- **THEN** automatic recovery does not remove it and reports a safe diagnostic when relevant

#### Scenario: Cache preservation
- **WHEN** shared vendor caches and per-invocation temporary volumes coexist
- **THEN** automatic recovery leaves all shared vendor caches untouched

#### Scenario: Recovery removal fails
- **WHEN** removal of a proven orphan fails
- **THEN** the CLI reports the failed removal without claiming success or converting an earlier tool/preparation failure into success

### Requirement: Interruption-safe exec finalization
`m2t exec` SHALL attempt bounded cleanup of resources belonging to its invocation on normal and catchable termination, including during preparation, while preserving native tool output and the original nonzero failure or conventional interrupt status. An uncatchable termination SHALL be recoverable only under the proven-orphan rules.

#### Scenario: Caught signal during preparation
- **WHEN** a catchable termination signal interrupts preparation after a disposable volume has been created
- **THEN** the CLI attempts its own cleanup and returns an interruption status rather than reporting tool success

#### Scenario: Caught signal during a running tool
- **WHEN** a catchable termination signal interrupts an active exec tool
- **THEN** the CLI stops only its own container, attempts cleanup and retains the interruption status and available native output

#### Scenario: Normal failure with cleanup failure
- **WHEN** the launched tool exits nonzero and subsequent cleanup fails
- **THEN** both errors are visible and the tool's original nonzero exit status remains authoritative
