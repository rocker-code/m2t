# Spec Delta

## MODIFIED Requirements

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
