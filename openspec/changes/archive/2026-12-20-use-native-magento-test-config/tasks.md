# Tasks

## 1. Initialize only the two project files

- [x] 1.1 Capture the `20684fa` baseline on disposable fixtures using design decision 4. Record reproducible commands, sample conditions, first/repeated selection timings, file counts and authorization boundaries for A1-A3.
- [x] 1.2 Set native defaults in `project.py` and record all fields, including explicit init XML selectors, before computing findings. Extend `tests/cli/init.bats` and shared fixtures to verify the full JSON example, omitted fields, root variants, absent suites, custom paths and conflicts between equal-content files with different names.
- [x] 1.3 Remove derivative publication and source rewriting. Keep input validation, locking, template-first publication and recovery. Verify exactly two new files with read-only suite directories, zero on repeat, no changed Git index or source bytes/modes, no key rotation after interruption or concurrency, and safe rejection of unsafe XML, paths and lost templates.
- [x] 1.4 Update init help, README, `docs/wiki/Configuracao.md` and the distributed skill. Check installed guidance and CLI tests for authorization, explicit selectors, two files to review, v1 `created`/`preserved`/`missing`, and the distinction between static availability and execution.

## 2. Use selected sources for unit and integration

- [x] 2.1 Align `m2t-unit`, `m2t-lib.sh`, `m2t-install-config` and integration phase defaults with the host. Exercise native and custom XML and installation paths, including a missing selected file alongside a decoy. Verify exit 78 before provisioning, unchanged relative references and successful selection without GraphQL fixtures.
- [x] 2.2 Verify `m2t-sync`, direct selection, manifest overrides and resume with native inputs. Add coverage for local edits, changes between selection and snapshot, successful unchanged resume and rejection of changed XML, installation bytes or project settings before child launch.
- [x] 2.3 Update unit and integration help, daily-use and command guides, log assertions and `tests/benchmark/report_test.py`. Verify selected source names for default and override runs, instrumentation confined to the disposable benchmark clone and unchanged benchmark policy.

## 3. Apply GraphQL policy in the private runner

- [x] 3.1 Separate source structure validation from effective value enforcement in `project.py`. Extend `tests/cli/graphql-command.bats` to cover Magento's placeholder, omitted constants, malformed XML, DTDs, duplicate protected constants, mismatched `--config` and missing or untracked selected inputs. Verify invalid selections stop before Docker and registration.
- [x] 3.2 Align GraphQL phase defaults and verify the private rendered XML in `m2t-graphql` before application preparation. Extend `tests/runner/application-phases.bats` and runner checks for all five protected values, private installation path, unsafe effective settings, preserved relative paths and unchanged source bytes.
- [x] 3.3 Update GraphQL and history guides, skill examples and `tests/live/project_graphql.py`. Verify logs and `selection.config` name the chosen native or custom XML, the endpoint stays private, the synthetic key stays fixed and a selection-only change avoids reimporting the dump.

## 4. Verify the complete agent workflow

- [x] 4.1 Run the repository CLI/runner, installer, workflow and benchmark regression suites against the matching CLI and runner. Record results and check that active defaults and instructions no longer require generated suite copies.
- [x] 4.2 Run `tests/live/project_initialization.py`, `tests/live/project_graphql.py` and `tests/live/project_isolation.py` with disposable fixtures. Verify cold/warm behavior, grouped resume, independent worktrees, source integrity, isolated HTTP readiness and unchanged E2E controls. Identify any unavailable evidence explicitly.
- [x] 4.3 Repeat A1-A3 on the candidate under the baseline conditions. Deliver a comparison of interventions, generated and versioned files, first valid selection and warm timing distributions, separating host work from runtime phases. Investigate repeatable regressions and distinguish synthetic measurements, estimates and unverified consumer performance.
