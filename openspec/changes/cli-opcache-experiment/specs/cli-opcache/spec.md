## ADDED Requirements
### Requirement: Opt-in CLI OPcache
M2T SHALL leave CLI OPcache disabled by default and enable it when M2T_OPCACHE_CLI=1. Unsupported values SHALL fail with configuration exit code 78 before touching Docker.

#### Scenario: Enable the experiment
- **WHEN** a user sets M2T_OPCACHE_CLI=1
- **THEN** the runner and child PHP commands use CLI OPcache with comments and timestamp validation retained and JIT disabled

#### Scenario: Normal execution
- **WHEN** no mode is provided
- **THEN** the normal M2T execution keeps CLI OPcache disabled and does not change sandbox cleanup

### Requirement: Verify the measured mode
The manual benchmark SHALL allow choosing 0 or 1 and record the actual mode from the measured PHPUnit process.

#### Scenario: Requested mode is ineffective
- **WHEN** PHPUnit did not use the requested OPcache mode
- **THEN** the benchmark fails as an invalid experiment and preserves available measurement artifacts

#### Scenario: Valid experiment
- **WHEN** both runs pass with the requested mode
- **THEN** reports identify that mode and do not impose a performance budget
