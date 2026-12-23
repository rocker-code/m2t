# Design

## Context

At `20684fa`, `skills/m2t-integration-tests/scripts/lib/project.py` publishes three XMLs and two installation files alongside Magento sources. `tests/cli/init.bats` checks byte equality for four copies. GraphQL gets protected constants during derivation, then `runner/bin/m2t-effective-phpunit.php` applies the sandbox policy again, including a different installation path. All three suites already use private effective XML. See [proposal.md](proposal.md) for motivation.

## Goals / Non-Goals

**Goals:** Keep source selection cheap and deterministic across worktrees. Reuse existing configuration, locks, private rendering and integrity checks. Make first-use cost and warm selection cost independently verifiable.

**Non-Goals:** Implicit init, a new configuration store, additional runner services, global keys, creating dumps, editing E2E, changing the performance budget, caching snapshot exclusions or migrating pre-release checkouts.

## Decisions

### 1. Publish two files and record every path

Keep the project lock, safe directory traversal, exclusive publication and template-first ordering. Replace the suite write plan with source selection and validation. On a fresh conventional project, publish the key-bearing template and then this `.m2t/config.json`:

```json
{
  "version": 1,
  "magento_root": "src",
  "unit": { "phpunit": "phpunit.xml.dist" },
  "integration": {
    "phpunit": "phpunit.xml.dist",
    "install_config": "etc/install-config-mysql.php.dist"
  },
  "graphql": {
    "phpunit": "phpunit_graphql.xml.dist",
    "install_config": "config/install-config-mysql.php.dist",
    "dump": "db/dump.sql",
    "env_template": ".m2t/templates/env.php.template"
  }
}
```

Use the discovered or selected root in place of `src`. Materialize all fields from independent per-project settings so each path can be edited directly. Use the same defaults for omitted optional fields. A minimal JSON would hide available choices. A new schema version would add a compatibility branch before the first release.

Keep the existing init XML selectors as suite-local filename choices. Apply them before computing findings and publishing settings. Validate explicitly named sources before writes. For existing settings compare the resolved path with the requested path; reject retargeting even for byte-identical files. Keep an existing reviewed template intact. If an initialized project loses it, return `missing_template`; if interrupted after publishing it, reuse it on retry.

Retain safe validation of present suite inputs during init, including XML structure and bounded PHP template checks without executing checkout code. Missing conventional inputs populate `missing`; existing selected project-relative paths populate `preserved`. `configured` reports presence only. `init` never reads the dump contents or changes the index. Absence of a dump can coexist with exit 0. The consumer supplies compatible synthetic data separately.

### 2. Resolve once per selection, using the current worktree

Use existing `locate`, configured root verification and suite-relative resolution. Only initial discovery needs to search for candidate applications. Keep `snapshot_exclusions` current for nested installations and repositories; it protects isolation independently of discovery. Avoid extra scans, subprocesses, filename searches and persisted copies on the execution path.

| Command | PHPUnit source | Other selected inputs |
| --- | --- | --- |
| `unit` | Safe command override or `unit.phpunit` | No installation or GraphQL inputs required |
| `test` | Permitted direct or manifest override, otherwise `integration.phpunit` | `integration.install_config` |
| `graphql` | `graphql.phpunit`; `--config` must match | `graphql.install_config`, template and dump |

Preserve current configuration safety checks across paths, with required content checks scoped to the requested suite. The GraphQL Git check still covers the configuration plus its four selected inputs. A tracked path can have local edits: verify actual worktree bytes. Retain the configuration and suite digests across `m2t-sync`, batch admission and resume. Use selected source names in logs, run records and benchmark provenance. Do not search for `*-m2t*` files; an explicitly selected safe path always follows the ordinary rules.

### 3. Verify the private GraphQL configuration before using it

```text
worktree (read only)            isolated runner
selected XML + install source --> verified snapshot
                                    |
                                    v
                               private install settings
                                    |
                                    v
                               effective PHPUnit XML
                                    |
                                    v
                               validate sandbox policy
                                    |
                                    v
                               preparation and PHPUnit
```

Keep XML structure, size, DTD, duplicate and unsafe path checks on the host. Treat source constants as data to replace: Magento's native `TESTS_BASE_URL` may contain `http://magento.url`. Never use a source endpoint to connect. Requiring a pre-normalized XML would recreate the need for a second file.

Use the existing private renderer once. Move `m2t-graphql`'s source-value check to verification of the effective document before setup, requests or tests. Verify the five protected constants exactly once each, including the installation reference resolving to `/m2t/etc/install-functional.php` rather than the source-side `config/install-config-mysql.php`. Keep `/m2t/etc/install-config-mysql.php` private for integration. Preserve relative bootstrap, filter, extension and suite semantics. A malformed source or unsafe effective configuration fails closed.

Align defaults in `m2t-unit`, `m2t-lib.sh`, `m2t-install-config` and `m2t-phase-state.php` with the host. Keep source/snapshot equality checks and phase-specific input fingerprints: a selection-only change must not trigger a GraphQL dump import. Keep the existing benchmark's instrumented XML confined to its disposable clone.

### 4. Measure the workflow at distinct boundaries

Compare `20684fa` and the candidate on matched disposable Git fixtures using `tests/cli/init.bats`, `tests/live/project_initialization.py` and `tests/live/project_graphql.py` as references. Use the same host, layout, suite sources, filters and dependency conditions. Record revisions, commands, interventions, published files, inputs to version, repetitions, median and range. Alternate revisions for at least five paired samples; separate synthetic results and estimates from live measurements.

- **A1:** Without authorization, `m2t unit BatchPassTest.php` must stop at 78 with unchanged Git state. In fresh authorized copies, measure `m2t init --json` and first successful host selection separately and together. Compare three files to two on unit-only fixtures and seven to two with complete sources. Report the blocked path separately.
- **A2:** Repeat init after an XML edit; compare byte hashes, modes and unchanged key without printing it. Verify a linked worktree at the reviewed revision and independent local path edits. Time repeated host selection without init. Verify cold and warm executions and grouped resume against equivalent selections.
- **A3:** Omit `db/dump.sql`; check JSON and each public command with a valid suite target. Repeat GraphQL with an untracked dump, then a tracked compatible fixture. Record the blocking stage, recovery and actual result separately.

For host selection use `python3 -IB skills/m2t-integration-tests/scripts/lib/project.py select <checkout> <unit|integration|graphql> ''` from each M2T revision. Verify nonempty output and expected paths; include the five Git checks for GraphQL admission or report them separately. This measures project/suite resolution only. Measure public command wall time and available preparation phases separately, including time to PHPUnit where observable. Do not add overlapping phases, change existing CI limits or infer a runtime speedup from fewer files. Investigate repeatable regressions before accepting the change.

## Risks / Trade-offs

- **Native files can change on upgrades** → Exercise edited XML, installation files and explicit paths; compare the current snapshot and reject unsafe resume.
- **A permissive source check could expose an external endpoint** → Test placeholders, duplicate constants, unsafe effective settings and isolated HTTP readiness before accepting results.
- **Fixture defaults can hide stale assumptions** → Test fresh native-only checkouts, omitted fields and custom paths, including a former filename present as a decoy.
- **Synthetic timings cannot establish consumer performance** → Label the fixture and environment; record unavailable live evidence explicitly.

## Migration Plan

Deliver host CLI, runner, fixtures, guides and skill together. No consumer migration or cleanup is scheduled. Roll back the CLI and runner together and recreate disposable fixtures from the matching revision; preserve all user-managed files and reviewed keys.
