## ADDED Requirements

### Requirement: Effective PHP memory measurements for integration tests
For a single `m2t test` PHPUnit invocation, M2T SHALL report the observed effective PHP memory limit and the available PHP allocation peak in its bounded result. Both observations SHALL come from the main PHPUnit process, with each missing or invalid measurement explicitly marked unavailable. A failure before reaching PHPUnit SHALL retain its preparation diagnosis.

#### Scenario: The suite overrides the startup memory setting
- **WHEN** the main PHPUnit process applies a selected XML, forwarded `-d` or bootstrap override to `memory_limit`
- **THEN** the result reports the limit observed in that process after the applied changes, including unlimited when effective, and the observed PHP allocation peak in bytes if available

#### Scenario: Memory observation is unavailable
- **WHEN** a PHPUnit launch is reached but its observation is missing, malformed or cannot be attributed to the invocation
- **THEN** the result marks the relevant fields unavailable, never substitutes a configured default, child or shell measurement, and retains the original execution result

### Requirement: Confirmed PHP memory-limit exhaustion
M2T SHALL attribute a failure to PHP memory-limit exhaustion only when there is evidence of a fatal limit exhaustion in the main PHPUnit process of that invocation. The bounded stderr failure SHALL identify the confirmed cause and show the available memory measurements without changing status, native diagnostics in the private log, or report behavior.

#### Scenario: The main PHPUnit process exhausts its limit
- **WHEN** PHP raises an attributable fatal allocation error for the effective memory limit in the running PHPUnit process
- **THEN** the result identifies confirmed PHP memory-limit exhaustion, shows the effective limit and available peak or explicit unavailability, keeps the original failure status and log reference, and retains the native fatal error in the private log

#### Scenario: Another failure resembles exhaustion
- **WHEN** the process exits nonzero without attributable fatal memory-limit evidence, even if a test prints an exhaustion message or a subprocess emits a real one
- **THEN** the result retains the ordinary failure diagnosis and status without claiming PHP memory-limit exhaustion
