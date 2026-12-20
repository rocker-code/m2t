# Tasks

## 1. Project discovery and settings

- [x] 1.1 Separate project discovery from the existing integration guard in `lib/worktree.sh`. Extend `tests/cli/worktree.bats` to verify nearest configuration, checkout boundaries, nested invocation, `--worktree`, `--magento-root`, single and ambiguous installations, and unit-only projects.
- [x] 1.2 Implement a shared v1 settings reader with the defaults in `design.md`. Verify equivalent full and sparse configurations for `src`, `.` and nested roots, and reject unknown or duplicate fields, wrong types, unsupported versions and oversized input.
- [x] 1.3 Confine each path to its documented base before opening it. Test symlink components, traversal, devices, excluded runtime files and unrelated checkouts with synthetic fixtures; verify rejection without reading their contents or using a fallback.
- [x] 1.4 Document the project, Magento and suite path bases in the configuration guide. Verify that the example JSON loads and resolves each file correctly from a module subdirectory.

## 2. Explicit initialization and distribution

- [x] 2.1 Add `init` dispatch, help and noninteractive argument handling. Test valid and invalid selections with closed stdin and command stubs that fail on any Docker, PHP, Composer, database or project-script invocation.
- [x] 2.2 Derive the three PHPUnit XMLs and two installation files using the exact names in `project-initialization`. Test stock and explicit XML sources, relative bootstraps, filters and extensions, protected GraphQL settings, malformed XML and missing suites. Compare original bytes and permissions before and after.
- [x] 2.3 Package a generic `env.php.template` source and generate one fixed random test key per new project. Check that independent initializations differ, reviewed templates survive retries and checkouts, and a missing previously initialized template produces restoration guidance without generating a replacement key.
- [x] 2.4 Preflight and serialize writes, publish complete files without replacement and publish new configuration last. Test concurrent agents, interrupted publication, conflicting selectors and reruns with edited derivatives. Verify that the Git index, ignore rules, E2E files and existing dump remain unchanged.
- [x] 2.5 Return the bounded `init --json` contract for success and failure. Assert one parseable object, matching exit status, ordered path lists, safe guidance and suite findings for incomplete projects, missing dumps and partial writes. Verify that no key, fixture contents or test success claim appears.
- [x] 2.6 Include the helper and template in install and update payloads. Update README and distributed skill instructions for write authorization, explicit source selection, versioning and JSON recovery. Run installer and guidance tests and repeat the documented initialization using an isolated installation outside this repository.

## 3. Snapshot and dependency isolation

- [x] 3.1 Pass the selected application directory through vendor, unit and persistent dependency preparation. Extend dependency tests across layouts with a local Composer package and versioned script input; verify warm reuse for unchanged inputs and no incompatible reuse after retargeting.
- [x] 3.2 Map the selected application to `/app/src` in snapshot preparation and transfer required project inputs separately. Test `.` and nested roots, a competing `src` directory, stale receiver files and unreadable runtime files; verify only allowed inputs reach the intended scope, including after a root change.
- [x] 3.3 Apply the same selection to lifecycle, SQL and cleanup routing while keeping worktree and job ownership checks. Verify independent environments, lock contention and safe scoped recovery with missing suite inputs in CLI tests. Document the recovery commands and confirm their target in the test output.

## 4. Initialized test execution

- [x] 4.1 Require initialized projects for `unit`, direct and grouped `test`, resume and `graphql`. Migrate shared CLI fixtures and assert exit 78 with `project_not_initialized` and `m2t init --json` before Docker, registration or checkout writes. Keep help, doctor, standalone PHP preflight, evidence queries and E2E covered without initialization.
- [x] 4.2 Resolve unit tests and unit XML from the selected application in CLI and runner. Extend `unit.bats` for explicit overrides, unchanged filter argv, invalid selections and a unit-only checkout with no application services.
- [x] 4.3 Replace implicit integration XML precedence and fixed installation paths with the configured derivatives and safe `--config` override. Test selection from a nested directory, missing files, globs, private runtime overrides, phase invalidation, exit status and explicit report destinations.
- [x] 4.4 Align manifest resolution, child commands, coverage and resume identity with direct integration. Extend `groups.bats` for consistent filters and overrides, invalid manifests exiting 64 and changed roots or settings refusing resume with 78 before launching children or replacing prior evidence.
- [x] 4.5 Update unit, integration and grouped examples in help, skill and guides. Run the documented selections against initialized fixtures and verify each resolves the intended application and PHPUnit file.

## 5. Project-configured GraphQL

- [x] 5.1 Remove adapter selection from the GraphQL CLI and runner. Extend `graphql-command.bats` for both retired option forms (64), nonempty `M2T_GRAPHQL_ADAPTER` (78), conflicting XML, and missing, untracked or unsafe configured inputs. Confirm rejection before Docker and successful selection without an adapter.
- [x] 5.2 Separate E2E rendering from GraphQL project settings. Verify the existing E2E adapter, scenario, template and loopback handoff with E2E tests, independently of `.m2t/config.json` and the GraphQL hostname.
- [x] 5.3 Render the selected test template, installation file and XML privately with scoped service credentials. Remove the built-in GraphQL key and fixed dump path. Test a custom dump location, preservation of the template key, unresolved placeholders and rejected external endpoints before import or service use.
- [x] 5.4 Align Compose DNS, URL validation, Magento settings, allowed domains and readiness with `http://m2t.test:8080/`. Verify a valid private `/graphql` response, refusal of invalid responses and no published endpoint or host-file changes.
- [x] 5.5 Update phase identities and baseline validation for the application, dump, environment template, installation inputs and endpoint policy. Verify that changing each invalidates stale proof, selection-only changes avoid reimport and failed preparation withholds readiness while preserving scoped recovery and hygiene.
- [x] 5.6 Update the GraphQL guide and agent examples for the breaking migration. Verify examples distinguish static availability from tracked inputs and successful execution, explain synthetic dump/key compatibility and preserve independent E2E instructions.

## 6. Run evidence and consumer migration

- [x] 6.1 Record the actual selection in private logs and `m2t.run` v1, using a null adapter for new GraphQL runs. Extend progress and registry tests for ordering, bounded messages, safe metadata, historical record reads, verification and export. Check the documented `runs show --json` example against a new record.
- [x] 6.2 Use scope-specific snapshot paths for fingerprints and report attribution. Verify excluded files do not affect identity, copied inputs do, and early failures cannot inherit stale JUnit or timings. Check explicit report copies, combined GraphQL phase timings and original exit status.
- [x] 6.3 Adapt `tests/benchmark/run.py` to initialize only its disposable copy and use the resolved integration XML. Run benchmark tests to verify relative bootstrap behavior, unchanged source checkout, fixture identity and rejection of incomparable measurements without changing performance budgets.
- [x] 6.4 Migrate maintained workflows, live checks and `scripts/smoke-released-search.sh` to project-neutral fixture selection and configured commands. Test rejection of dirty, uninitialized or mismatched pinned fixtures and verification of the new selection record. Document the authorized fixture prerequisite and rollback without changing external repositories, secrets or deployment settings.

## 7. Cross-suite acceptance

- [x] 7.1 Exercise the installed CLI and matching runner on disposable initialized projects across the layout matrix. Confirm positive PHPUnit counts for available suites, cold and warm behavior, grouped resume, intact source files, and independent unit/integration operation without GraphQL inputs.
- [x] 7.2 Run concurrent worktrees and sandbox IDs with the same internal hostname. Verify isolated databases, HTTP responses, reports and scoped recovery after interruption, with no cross-job cleanup or leakage into E2E.
- [x] 7.3 Run the repository regression checks and inspect maintained execution paths for remaining consumer-specific defaults. Record the results and any unavailable live proof explicitly; require an authorized clean initialized fixture for release evidence without publishing a release.
