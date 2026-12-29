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
Each supported version SHALL return one non-null result with integer `schema` and `revision`, nonempty strings `magento`, `profile`, `runner` and a `services` object of nonempty `db`, `search`, `amqp` and `cache` IDs from reviewed variants. Policy MUST distinguish intended coverage from fixture evidence and exclude release digests and project-selected image locations.

#### Scenario: M1 initial profile targets
- **WHEN** the exact version is 2.4.7-p10, 2.4.8-p5 or 2.4.9
- **THEN** revision 1 selects m247, m248 or m249 respectively without changing active runtimes or asserting suite success

#### Scenario: M2 adjacent releases
- **WHEN** the version is a neighboring patch, another base release or an unlisted line
- **THEN** resolution returns `unsupported_version` without approximating a match

### Requirement: Safe rejection
Failures SHALL precede pulls and return a stable error code and short English correction identifying the input, without usable selection, raw input disclosure, project mutation or platform-check bypass.

#### Scenario: M3 incompatible evidence
- **WHEN** products disagree, recognized source evidence conflicts or a root constraint excludes the exact version
- **THEN** resolution fails with `conflicting_version` even if one value is supported

#### Scenario: M3 unsafe metadata
- **WHEN** a present lock or required root document is unsafe, malformed or contains invalid relevant metadata
- **THEN** resolution fails with `invalid_metadata` without falling back to weaker evidence

### Requirement: Validated package policy
The package build SHALL reject invalid matrix data before producing a distributable archive. Checkout and packaged consumers MUST use the same reviewed policy and resolution behavior.

#### Scenario: M3 invalid policy
- **WHEN** policy has missing fields, duplicate keys or profiles, unresolved or wrong-kind references, unsupported schema or overlapping coverage
- **THEN** validation fails with `invalid_matrix` even for defects outside the selected row

#### Scenario: M4 package equivalence
- **WHEN** checkout and verified package resolve the same valid and invalid inputs offline
- **THEN** complete results including schema and revision or failure codes and guidance agree
