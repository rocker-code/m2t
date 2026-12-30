## ADDED Requirements

### Requirement: Verified suite runtime
After normal v1 initialization, each `m2t --worktree <root> unit|test|graphql <path>` invocation SHALL resolve the current selected root, exact product, manifest, lock and active package before reuse. On Linux amd64 it SHALL verify compatible image identities, platform and observed PHP, Composer, installed Magento, locked PHPUnit and required service versions before success, without host PHP, edition switches, bypassing platform checks or modifying project inputs.

#### Scenario: R1 native suite selection
- **WHEN** each of the three commands runs on each of 2.4.7-p10, 2.4.8-p5 and 2.4.9
- **THEN** unit uses only the runner, integration installs a native independent schema with database, search and AMQP, and GraphQL additionally uses cache, its matching dump, template, test key and freshly valid index over a ready HTTP endpoint
- **AND** no command connects to a developer database or publishes new host ports

#### Scenario: R3 incompatible inputs
- **WHEN** an unsupported or conflicting version, incompatible lock, invalid package, mismatched observed runtime or incompatible override is detected
- **THEN** execution fails before using incompatible state with a bounded English correction, unchanged project files and no private log disclosure
- **AND** supported development overrides require explicit selection and compatibility checks

#### Scenario: R6 recovery
- **WHEN** a required image disappears or service readiness times out
- **THEN** only missing required images are reacquired and verified, or execution fails within the configured bound with recovery limited to owned resources

### Requirement: Compatible and independent sandbox reuse
M2T SHALL preserve sandbox IDs and isolate writable vendor, generated and temporary files, schemas, volumes and indexes by owner and compatibility. Reuse MUST account for applicable project, lock, platform, PHP, runner, package, service configuration and baseline inputs. Only verified compatible images, immutable dependencies and compatible database processes with independent tenants MAY be shared.

#### Scenario: R2 warm distinct sandboxes
- **WHEN** versions alternate with warm caches and distinct sandbox IDs
- **THEN** each sees only its own writable data and compatible dependencies

#### Scenario: R4 checkout transition
- **WHEN** the same worktree switches from 2.4.9 to 2.4.7-p10 and back
- **THEN** each supported run chooses the correct PHP and data without manual cleanup and previous owned resources remain addressable
- **AND** an incompatible engine never opens an existing data directory; uncertain ownership or compatibility requires isolation or safe scoped recovery guidance

#### Scenario: R5 concurrent teardown
- **WHEN** two stores run concurrently and one is stopped
- **THEN** the peer's process, database, files and searchable index remain intact and usable without global pruning

### Requirement: Trustworthy native execution
M2T SHALL honor the selected native configuration, supported flags, filters, progress conventions and requested JUnit export across locked PHPUnit generations. It SHALL preserve native failures through reporting and cleanup and distinguish preparation errors from assertion failures.

#### Scenario: R1 executed selection
- **WHEN** a representative filtered native case succeeds
- **THEN** fresh run evidence identifies the selected test and positive execution with its expected assertion outcome; setup, stale reports, empty and skipped-only selections cannot establish compatibility

#### Scenario: R7 failed assertion
- **WHEN** a native assertion fails under each pinned generation
- **THEN** the CLI returns the native nonzero status and retains available failure evidence with a bounded diagnostic and private log handling
