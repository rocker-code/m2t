# Tasks

## 1. Compatibility policy

- [x] 1.1 Add revision 1 data and rationale beside the host skill resources. Cross-check every target against the cited Adobe rows, upstream roots, lock requirements and restore evidence; document exact coverage, project PHPUnit and remaining proof gaps.
- [x] 1.2 Validate the entire policy in one host helper. Add offline tests under tests/installer proving all three mappings and rejection of duplicate keys, invalid types, missing fields, bad references, overlapping versions and duplicate IDs (M1–M3).

## 2. Project resolution

- [x] 2.1 Reuse project.py selection and confined reads. Test selected nested and source roots, exact requirements, locked editions separately and together, and ignored unrelated versions without vendor. Exercise the three delivered roots read-only and compare with minimal offline cases (M1).
- [x] 2.2 Implement and document constraint handling, result fields and failure guidance. Test p9 versus p10, neighbors of each pin, unsupported lines, range-only inputs, conflicting products, excluded pins, invalid JSON and unsafe files. Assert unchanged files and no external commands or network (M2–M3).

## 3. Package and consumer contract

- [x] 3.1 Update distribution inventory, generated bootstraps and tagged package validation. Extend tests/installer/package_test.py with corrupt tagged policy cases and verify rejection before output; run bootstrap and distribution regressions (M3).
- [x] 3.2 Compare isolated extracted and checkout resolution for positive and negative cases including revision, every variant and guidance. Confirm existing CI runs the tests and document the shared internal entry point with a tested example (M4).

## Validation

| Acceptance | Implementation | Proving evidence |
|---|---|---|
| M1 deterministic profiles | 1.1–2.1 | `compatibility_test.py` source and product cases and three read-only metadata checks passed |
| M2 boundaries | 1.2, 2.2 | `ResolutionTest` constraint and adjacent patch tests passed |
| M3 safe failure | 1.2, 2.2, 3.1 | Negative metadata, `PolicyTest` and corrupt tagged build tests passed |
| M4 identical distribution | 3.1–3.2 | `PackageTest.test_isolated_resolver_parity` and bootstrap/distribution regressions passed |

## Workflow follow-up

- Record the verified contract on #138 before downstream integration, including types, nullability, supported pins, examples and errors. Keep private provenance in the handoff.
