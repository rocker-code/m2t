# Tasks

## 1. Select one native test (P04, P06, P11, P12)

- [ ] 1.1 Confirm #127 records the design's CLI contract before implementation. Check current policy, pinned store paths, lock versions, checksums, Magento root, selection and candidate image inputs against the design table; stop on drift.
- [ ] 1.2 Add Functional dispatch, focused help and early selection/export checks in `cli.sh`, `cmd_graphql.sh` and `project.py`. Cover F3, literal paths, nested and dirty roots, duplicate options, unsafe XML, unsupported actions, overrides and no provisioning on refusal in `tests/cli/functional.bats`.
- [ ] 1.3 Update the distributed skill and English Commands, Daily-use and Agents guides with prerequisites, supported XML, example, privacy and recovery. Verify help, example selection and bounded corrections without a TTY or Docker in checkout and installed commands.

## 2. Generate from the project lock (P03, P06, P07, P10)

- [ ] 2.1 Add the supplied XML and native runner support under `runner/bin/`. Extend `m2t-sync`, suite verification and image smoke checks. Test locked executables, input changes, unsafe settings and missing tools on the three runner variants.
- [ ] 2.2 Build isolated discovery, actor and generation scratch. In `tests/runner/functional.bats` verify exact single selection, duplicate and stale Cest rejection, checked actions, no source settings, unchanged read-only vendor and cleanup after failed generation.
- [ ] 2.3 Exercise the locked build and generation twice per pin in disposable environments before full browser runs. Record observed generated identities and configuration differences; verify the project XML path separately from the supplied identifier.

## 3. Prepare and retire a confined browser and store (P01, P02, P08, P09, P10)

- [ ] 3.1 Add Functional-only verified image acquisition and runtime binding in `image_catalog.py` and `project_images.py`. Extend installer tests for pin tampering, wrong platform, verified reuse, no unrelated pulls and unchanged package inventory. Exercise an anonymous 0.4.4 to candidate upgrade, repeat and rollback using the installer test harness.
- [ ] 3.2 Extend admission, runtime inventory, owner records and bounded disposal for Functional only. Extend `tests/installer/rest_lifecycle_test.py` for partial startup, replaced containers or mounts, conflicting jobs, interrupted cleanup, retries, concurrent peers and preservation of shared infrastructure.
- [ ] 3.3 Reuse functional preparation with a separate storefront router and probes. Verify search, product, asset and media handling, refusal of traversal and private files, bounded unready services and unchanged GraphQL, API and E2E behavior.
- [ ] 3.4 Start only the owned headless pair and fixed socket bridges. Check inspected mounts, network isolation, session identity and resource limits. Prove actual blocked external requests, redirects, subresources, forbidden schemes and loopback/control access against safe controlled destinations. Document browser prerequisites and recovery.

## 4. Prove the native result (P03, P04, P05, P07, P09)

- [ ] 4.1 Run the exact generated case and correlate native events, WebDriver actions, visible text, fresh report and process completion. Test F3 empty, skipped, stale, malformed, partial, duplicate, wrong identity, hidden text, readiness-only and contradictory outcomes in runner and report tests.
- [ ] 4.2 Extend private receipts, export, capture and offline `logs` selection. Exercise safe success and failure exports, conflicts, capture failure, interruptions and first-error precedence in CLI and log tests. Measure bounded success and repeated failure output and verify synthetic secrets stay private.
- [ ] 4.3 Add F1/F2 reproduction and observation to `tests/live/native-suites.py` and `matrix_cell.py` before enabling the jobs. Verify isolated checkout, mounted inputs, physical lock parity, runtime and rollback ownership. Run an actual wrong-SKU project XML, browser timeout and interrupted job alongside a peer; confirm stage, exit, disposal, peer survival, retry and unchanged clean and modified sources.
- [ ] 4.4 Run F1 through candidate init and Functional on each frozen store. Verify the selected test, search click, visible SKU, session, native and exported evidence and owned cleanup. Record actual counts and freeze exact per-pin expectations only after three real passes. Measure representative cold/warm phases, image transfer, CPU, memory and disk; document assumptions and costs in the validation evidence.

## 5. Require and report all 21 cells (P03, P04, P05, P07, P10)

- [ ] 5.1 After F1, extend the shared v1 verifier, `matrix_gate.py` and `runner-image.yml` for three Functional jobs. Extend `tests/installer/matrix_test.py` for V3, closed runtime fields, evidence replay, latest retry, partial results, always-run cleanup and all 21 required successes. Verify unchanged fork restrictions, permissions, candidate transfers, security checks and installed release proof.
- [ ] 5.2 Update `CONTRIBUTING.md`, the matrix Wiki and packaged compatibility guide with per-pin requirements, commands, counts and failure examples. Verify local single-cell reproduction against the recorded selections.
- [ ] 5.3 Extend the shared README summary and all 16 localized site reports. Verify trusted snapshot agreement, seven-day expiry, missing and failed cells, non-disclosure, accessible rendering and preserved peers in `tests/site/matrix_report_test.py` and `render_test.py`.

## 6. Integrated verification

- [ ] 6.1 Run the affected regression groups and strict OpenSpec validation. Reconcile F1/F2/F3/V3 with observed evidence, failed attempts, remaining risks and any invalidated checks before archive.

## Workflow follow-up

- Verify and archive the change, review synchronized specifications and update the changelog. On final clean HEAD run `tests/run.sh` and the installer and site suites from `CONTRIBUTING.md`. Keep final review, hosted `test`, all 21 checks, `Magento compatibility` and protected release verification separate from local evidence.
