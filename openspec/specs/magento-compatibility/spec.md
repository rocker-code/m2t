# magento-compatibility Specification

## Purpose

Give CLI, packaging and CI consumers the same reviewed runtime selection from local Magento project metadata.

## Requirements

### Requirement: Local product identity
M2T SHALL read only data from the selected Magento root and reviewed policy. It MUST prefer exact locked `magento/product-community-edition` and `magento/product-enterprise-edition` versions, reconcile all relevant root constraints and permit consistent exact source or product evidence without a product lock. Selection MUST require no edition or version flag, project execution, vendor tree, host PHP, Composer, database or network.

#### Scenario: M1 selected source
- **WHEN** discovery selects a `magento/magento2ce` source root with an exact version and no locked product
- **THEN** only that root determines the version even with other applications in the worktree

#### Scenario: M1 product installations
- **WHEN** either product or both lock the same version satisfying every product requirement
- **THEN** resolution uses that version regardless of application, framework or module versions and package order

#### Scenario: M2 absent product lock
- **WHEN** an application requires only an exact supported product version without a lock
- **THEN** it resolves that pin, while a range alone or unrelated version yields `ambiguous_version`

### Requirement: Exact coverage and result
After reconciling exact local versions, M2T SHALL match all three numeric components of `X.Y.Z` for profile lookup alone. Each match SHALL return one non-null result with integer `schema` and `revision`, the exact detected `magento`, nonempty `profile` and `runner` strings and a `services` object of nonempty `db`, `search`, `amqp` and `cache` IDs from reviewed variants. Policy MUST separate coverage from exact fixture evidence and exclude release digests and project-selected image locations.

#### Scenario: M1 initial profile targets
- **WHEN** the exact version is `2.4.7-p10`, `2.4.8-p5` or `2.4.9`
- **THEN** policy schema 2 revision 2 selects `m247`/`php83`, `m248`/`php84` or `m249`/`php85` respectively, preserving Composer and service selections without changing active runtimes or asserting suite success

#### Scenario: M2 adjacent releases
- **WHEN** a recognized source, exact product requirement or product lock establishes `2.4.7`, `2.4.8` or `2.4.9`, plain or with any valid `-pN` suffix
- **THEN** the corresponding profile applies independently of fixture order or patch number, including `2.4.7-p1`, `2.4.8-p6` and `2.4.9-p123`
- **AND** the detected version retains its original suffix when present, with no per-patch policy edit, override or lockfile change

#### Scenario: V1 Initialize a product under src
- **WHEN** the sole application under `src/` has matching community requirement and lock `2.4.8-p4`, valid suite inputs and available verified images
- **THEN** human and JSON init from the repository root succeed with `2.4.8-p4` and `m248` for inferred and explicit `src` selection, preparing the required images before publication
- **AND** warm repetition preserves project files and verifies cached images without further pulls or builds

#### Scenario: V4 Re-evaluate a switched checkout
- **WHEN** the same initialized worktree changes from `2.4.8-p4` to `2.4.8-p6` to `2.4.7-p9`
- **THEN** each invocation of `init`, `unit`, `test` or `graphql` selects `m248`, `m248` and `m247` respectively using the current exact version, without requiring reinitialization for suites
- **AND** only compatible verified state is reused; independent platform, installed version, service and test failures remain effective

### Requirement: Safe rejection
Failures SHALL precede image acquisition and publication and return a stable error code and short English correction identifying the input, without usable selection, raw input disclosure, project mutation or platform-check bypass. M2T MUST preserve CLI exit codes and JSON shapes.

#### Scenario: M3 incompatible evidence
- **WHEN** products disagree, recognized source evidence conflicts or a root constraint excludes the exact version
- **THEN** resolution fails with `conflicting_version` even if one value is supported or all candidates share a profile

#### Scenario: M3 unsafe metadata
- **WHEN** a present lock or required root document is unsafe, malformed or contains invalid relevant metadata
- **THEN** resolution fails with `invalid_metadata` without falling back to weaker evidence

#### Scenario: V5 Unlisted base
- **WHEN** the consistent exact version is `2.4.6-p9`, `2.4.10`, `2.4.80`, `2.5.0` or another unlisted base with or without a valid suffix
- **THEN** resolution returns `unsupported_version` with guidance about supported bases and no prefix or nearest match; init exits 78

#### Scenario: V6 Whole version grammar
- **WHEN** a locked product version has a zero, zero-padded or missing patch number, prerelease, extra component or other trailing text
- **THEN** resolution rejects it as `invalid_metadata`; only a full canonical numeric triple with an optional `-p` followed by a positive decimal integer without leading zeroes is valid

#### Scenario: V7 Patch-sensitive constraints
- **WHEN** the product lock selects `2.4.8-p4`
- **THEN** requiring `2.4.8-p5` or `>=2.4.8-p5` or locking another product at `2.4.8-p5` yields `conflicting_version`
- **AND** a satisfying range such as `>=2.4.8-p3 <2.4.8-p5` preserves `2.4.8-p4`, while a range without exact evidence yields `ambiguous_version`

### Requirement: Validated package policy
M2T SHALL validate every row before use or production of a distributable archive. Each profile MUST declare one unique plain base and a valid exact fixture within that base. Checkout and packaged consumers MUST use the same reviewed policy and resolution behavior for a given release.

#### Scenario: M3 invalid policy
- **WHEN** policy has missing fields, duplicate keys or profiles, unresolved or wrong-kind references, unsupported schema or revision, or overlapping coverage
- **THEN** validation fails with `invalid_matrix` even for defects outside the selected row

#### Scenario: V8 Overlap or mismatched fixture
- **WHEN** distinct profiles claim the same base with different fixture patches, a base includes a suffix, or a fixture falls outside its declared base
- **THEN** the entire matrix fails with `invalid_matrix` and the build produces no archive

#### Scenario: M4 package equivalence
- **WHEN** checkout and verified package resolve the same valid and invalid inputs offline, including `2.4.7-p9`, `2.4.8-p4`, `2.4.9-p1`, an unlisted base and a malformed version
- **THEN** complete results including schema and revision or failure codes and guidance agree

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
