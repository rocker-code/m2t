# test-service-readiness Specification

## Purpose
Defines how the disposable `m2t test` and `m2t graphql` instances prove their service dependencies ready, recover the one known transient boot failure, and report which phase failed and why, without endangering other instances.

## Requirements

### Requirement: Deterministic AMQP cookie initialization
Each instance's AMQP broker SHALL start with an Erlang cookie that already exists, is owned by the broker's user and is private to it, so a healthcheck or CLI running as root can never create an unreadable cookie first. This applies to both the integration and the GraphQL instances. The cookie is test-only and SHALL never be printed.

#### Scenario: Fresh integration instance boots AMQP
- **WHEN** `m2t test` creates a new instance and its AMQP container starts for the first time
- **THEN** the broker's cookie is owned by the broker's uid/gid with owner-only permissions, and AMQP becomes healthy without any recovery

#### Scenario: Existing instance with an unreadable cookie
- **WHEN** an existing AMQP data directory holds a cookie owned by another user
- **THEN** the next AMQP start makes it owned by the broker user before the broker reads it

### Requirement: Bounded recovery of the known AMQP boot failure
When readiness fails, the CLI SHALL restart AMQP once, then re-prove readiness of every service, only when AMQP is the only failed service and its recent log shows the cookie `eacces` error. It SHALL act only on the current instance and under its held run lock, and SHALL never retry more than once per run.

#### Scenario: First boot hits the cookie error
- **WHEN** readiness fails, AMQP is the only failed service and its log contains `Error when reading /var/lib/rabbitmq/.erlang.cookie: eacces`
- **THEN** the CLI announces the recovery, restarts only the current instance's AMQP service, waits for every service to become healthy again and, on success, continues to the next phase without reporting the first attempt as an error

#### Scenario: Same error after the recovery
- **WHEN** readiness still fails after the one recovery attempt
- **THEN** the command exits 69 with failure diagnostics that state the detected cause (unreadable AMQP Erlang cookie) and list the recovery already attempted, and performs no further restart

#### Scenario: Another service failed
- **WHEN** readiness fails and the runner, database, search or cache service is among the failed services, even if the AMQP log also shows the cookie error
- **THEN** no service is restarted and the command exits 69 with diagnostics naming the actually failed services

#### Scenario: Intentionally stopped services are not failures
- **WHEN** a service outside the readiness set is stopped on purpose during readiness, such as the GraphQL HTTP service
- **THEN** it is neither reported as a failed service nor prevents the recovery

#### Scenario: AMQP failed for an unrecognized reason
- **WHEN** AMQP is the only failed service but its log lacks the cookie signature
- **THEN** no service is restarted and the command exits 69 with AMQP diagnostics

#### Scenario: Another instance is running
- **WHEN** a recovery runs while other m2t instances, integration or GraphQL, are running on the same Docker host
- **THEN** their containers, volumes and networks are untouched and keep running

### Requirement: Readiness failure diagnostics
A readiness failure SHALL exit 69 and report, for each failed or still-starting service, its container state, health status and latest healthcheck output, plus a bounded excerpt of its recent log. It SHALL also report the recovery actions attempted and the readiness phase's elapsed time.

#### Scenario: Database or search does not become healthy
- **WHEN** the database or search service exits or stays unhealthy until the startup timeout
- **THEN** the error names that service with state and health, shows its last healthcheck output and a bounded log excerpt, says that no recovery was attempted, and gives the readiness elapsed time

#### Scenario: Diagnostics with credential-like values
- **WHEN** a service log or healthcheck output excerpt contains values for keys such as password, secret, token, cookie or authorization, or a URL with embedded credentials
- **THEN** those values are replaced by a redaction marker before being printed, the Erlang cookie file content is never printed, and an error message that merely names the cookie path, such as the `eacces` signature, stays readable

### Requirement: Docker unavailability is distinguished
The CLI SHALL report an unreachable Docker daemon as a Docker problem and SHALL NOT interpret it as a service failure that warrants recovery. The existing exit-code policy SHALL be kept: 78 when Docker is unusable before a run starts and 69 when it becomes unreachable during readiness.

#### Scenario: Daemon unavailable before the run
- **WHEN** the Docker daemon cannot be reached when a command starts
- **THEN** the command exits 78 with the existing Docker prerequisite message and touches no instance

#### Scenario: Daemon lost during readiness
- **WHEN** readiness fails and the Docker daemon no longer answers
- **THEN** the command exits 69 stating that the Docker daemon became unreachable, and attempts no AMQP recovery

### Requirement: Integration failures name their phase
`m2t test` SHALL identify which phase failed, as services readiness, snapshot synchronization, m2t preparation before PHPUnit, or PHPUnit, in a final stderr line that includes the original exit status. It SHALL return that original status unchanged, and stdout SHALL remain PHPUnit's output.

#### Scenario: PHPUnit reports failing tests
- **WHEN** PHPUnit runs and exits nonzero
- **THEN** stderr identifies the PHPUnit phase with its status, and the command returns PHPUnit's status

#### Scenario: Preparation fails before PHPUnit
- **WHEN** a runner step before PHPUnit fails, such as the platform check, database provisioning or install configuration
- **THEN** stderr identifies the preparation phase with the status, and the command returns that status

#### Scenario: Snapshot or readiness fails
- **WHEN** snapshot synchronization or service readiness fails
- **THEN** stderr identifies the snapshot or services phase, and no preparation or PHPUnit step runs

#### Scenario: Failure before the runner phase
- **WHEN** services readiness or snapshot synchronization fails
- **THEN** no JUnit or runner timing artifact left by an earlier run is exported to the host, and no last run is recorded for the failed attempt

#### Scenario: Stale phase marker from an earlier run
- **WHEN** an earlier run in the same instance reached PHPUnit and the current run fails before writing its own marker
- **THEN** the failure is not attributed to PHPUnit

#### Scenario: Runner without phase information
- **WHEN** the runner image predates the phase marker and the run fails
- **THEN** stderr says the failure happened in the runner without guessing preparation or PHPUnit, and the status is unchanged

### Requirement: GraphQL readiness guarantees are preserved
`m2t graphql` SHALL use the same bounded recovery and diagnostics while keeping its existing ordering. It takes the job lock before vendor and services work and stops HTTP before readiness. It refuses to synchronize if HTTP is running or an interrupted session cannot be stopped, and it reports its phases and timings as before.

#### Scenario: GraphQL first boot hits the cookie error
- **WHEN** a GraphQL job's AMQP fails readiness with the cookie signature as the only failed service
- **THEN** exactly one AMQP restart of that job's instance happens, the HTTP stop and synchronization guards still run before the snapshot, and the run continues to preparation

#### Scenario: GraphQL unrelated failure
- **WHEN** a GraphQL job's readiness fails for any other reason
- **THEN** no restart happens, the command exits 69, and the existing failure diagnostics are printed with credentials redacted
