# Proposal

## Why

M2T 0.4.3 finds Magento `2.4.8-p4` under `src/` but exits 78 before preparing images because the resolver only indexes exact fixture versions. [Issue #254](https://github.com/rocker-code/m2t/issues/254) lets developers use the reviewed runtime for their Magento base release without changing their project or lockfile.

## What Changes

- Select `m247`, `m248` or `m249` by the complete `2.4.7`, `2.4.8` or `2.4.9` base after validating and reconciling exact local versions. Accept plain releases and all valid `-pN` suffixes. Preserve the detected version through initialization, suite selection, branch changes and runtime checks.
- **BREAKING** for internal policy readers: replace exhaustive `versions` lists with one explicit `base` per profile in policy schema 2, revision 2. Validate unique coverage, exact fixture membership and all runtime references.
- Bind new catalog packages to revision 2. Keep approved `v0.4.3` downloadable and upgradable under its original policy, with full verification before activation.
- Correct unsupported-version guidance and examples. Keep CI and public results specific to the exact fixtures and selections exercised.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `magento-compatibility`: define base lookup, exact identity, rejection and package parity for init and suites.
- `global-distribution`: bind the reviewed policy and catalog to the release being verified across install, update and rollback.
- `project-landing-page`: explain base coverage and recovery in the README and Wiki while preserving exact evidence.

## Impact

The shared resolver, release image plan, bootstrap verifier and generated scripts, installed reader checks, native fixture validation, tests and guidance must agree. CLI shapes, exit codes, `.m2t` v1, image and service choices, suite prerequisites and the nine native jobs stay unchanged. No new dependencies, releases or fixture stores are required.

P04/P11 guide automatic selection and actionable errors; P03/P07 protect exact evidence. P02/P06/P10 preserve isolation, read-only resolution and verified installation. P01/P08/P09 preserve warm reuse, bounded acquisition and recovery.
