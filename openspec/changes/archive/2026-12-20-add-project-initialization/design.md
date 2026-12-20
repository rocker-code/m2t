# Design

## Context

See `proposal.md` for motivation. `scripts/` below refers to `skills/m2t-integration-tests/scripts/` unless identified as repository tooling. `lib/worktree.sh` identifies a checkout using both `src/composer.json` and an integration directory. `lib/vendor.sh`, `cmd_unit.sh`, `batch_manifest.sh` and `run_registry.sh` also embed that layout. `lib/cmd_exec.sh` already supports explicit Composer directories. The suite commands need a shared interpretation of the same project.

`cmd_graphql.sh` validates fixed inputs before Docker. `runner/bin/m2t-graphql` checks the source XML before `m2t-effective-phpunit.php` renders private overrides. Magento 2.4.8's stock `phpunit_graphql.xml.dist` contains a placeholder base URL. Merely renaming files leaves that check, the database import, network alias, probe and phase identity inconsistent. `m2t-e2e` also invokes `m2t-graphql render-test-env`.

The open `integration-test-runner-per-worktree` change assumes fixed `src/` paths and a consumer-specific XML preference. This proposal supersedes those assumptions for initialized tests. Reconcile that pending delta before any later archive of it. Existing persistent environment requirements still govern runtime configuration: versioned templates and private, per-execution outputs have distinct lifetimes.

## Goals / Non-Goals

**Goals:** Give an agent one explicit checkout-writing operation, stable selection across directories, and a deterministic way to tell which suites have inputs. Keep test-time writes inside owned environments except for explicitly requested reports. Maintain warm reuse, private service boundaries and accurate evidence.

**Non-Goals:** Automatic initialization during tests, implicit migration or legacy selectors, arbitrary adapter programs, dump generation, production support, changes to the E2E manifest or endpoint, rewriting historical records, or editing external consumers. Generic tools and hooks keep their existing Composer selection and access semantics.

## Decisions

### 1. Resolve a project once per invocation

Dispatch `init` before the normal test worktree guard. Use a packaged helper with the existing host Python runtime for bounded JSON, filesystem and XML handling. Keep one validated settings model for init, suite selection and batch preparation. Transfer validated fields as data, never executable shell text. Include the helper and template source in the repository installer allowlist, installed skill and update verification.

Use the canonical Git worktree containing `--worktree` or the current directory as the initial project boundary (the explicit directory or current directory outside Git). Look for an existing `.m2t/config.json` from the starting directory upwards within that boundary. Stop at the nearest match, including an invalid one. An initialized root is authoritative. For a new project, discover applications via `composer.json`, `bin/magento` and `app/bootstrap.php`; inspect file identity only. Exclude VCS metadata, dependencies, generated data, symlinks and nested checkouts. Require one candidate or explicit `--magento-root`. Fail on incomplete discovery. `src` is the configuration default, never a tie-breaker. Tests always require the configuration, even for a conventional checkout.

Validate argument syntax separately (64), project/configuration failures (78) and invalid explicit worktree targets (65). Reject an invalid root or configuration before state creation. Validate suite availability only for the requested operation. Keep `help`, `doctor`, `exec`, existing run/batch queries and E2E independent. Scoped lifecycle, SQL and cleanup commands resolve initialized layouts consistently and retain existing ownership checks; preserve access to existing evidence and safe cleanup when inputs are missing.

### 2. Explicit, versionable defaults

Generate the following complete project configuration. Reading a partial v1 object fills omitted sections and keys from these defaults. Resolve `magento_root`, `dump` and `env_template` from the project directory. Resolve suite settings from `<magento_root>/dev/tests/{unit,integration,api-functional}` respectively.

```json
{
  "version": 1,
  "magento_root": "src",
  "unit": { "phpunit": "phpunit-m2t.xml.dist" },
  "integration": {
    "phpunit": "phpunit-m2t.xml.dist",
    "install_config": "etc/install-config-m2t-mysql.php.dist"
  },
  "graphql": {
    "phpunit": "phpunit-m2t-graphql.xml.dist",
    "install_config": "config/install-config-m2t-mysql.php.dist",
    "dump": "db/dump.sql",
    "env_template": ".m2t/templates/env.php.template"
  }
}
```

Use a strict field and file-type allowlist with bounded sizes for metadata, root-confined regular files and no symlink components. Reject paths into credentials, runtime files and excluded trees before opening inputs. Only the root can equal `.`. Keep test arguments Magento-relative. Explicit CLI or manifest XML overrides for unit/integration retain priority within the suite. A GraphQL `--config` must match the selected XML. Remove the legacy GraphQL option and environment selector from parsing, runtime propagation and environment capture except for explicit rejection. A compatibility branch would preserve two competing sources of truth.

### 3. Generate once, preserve thereafter

Default to the stock files enumerated in `specs/project-initialization/spec.md`. Allow `--unit-config`, `--integration-config` and `--graphql-config` to choose a reviewed source XML filename in that suite at init. Keeping derivatives alongside their sources preserves relative references. Reject missing explicit inputs and unsafe XML including DTDs and duplicate protected constants. Never evaluate PHP on the host. Copy the two distribution installation templates as data. Preserve custom suite options; normalize GraphQL's protected settings in the derivative, including its internal URL. Restrict sources to test files reviewed for versioning; do not copy local generated installation files.

Preflight the full write set before creating files. Serialize by canonical project, stage complete files privately and publish each with exclusive no-replace semantics, checking directory ownership and path identity again. Publish new config last. Preserve existing config, valid derivatives, template and E2E tree byte for byte; report incompatible selectors and invalid existing files instead of replacing them. A retry can complete missing stock derivatives using available sources. If an initialized project has lost its key-bearing template, report restoration guidance; never rotate its key. Record any completed writes on failure. Never stage files, modify ignores or commit for the agent.

Render the versioned template from a generic m2t resource, generating a Magento-compatible random test key once (32 random bytes in Magento's base64 representation). Store the literal only in the project's template. Leave isolated connection values as approved placeholders. Treat the key as public synthetic fixture data. No key override, shared host store or secret lookup. A previously encrypted fixture may require an explicitly reviewed compatible **test** key in this template. Init cannot establish that a dump will decrypt or install.

`--json` emits one v1 object on success or failure, with `action: init`, `result: success|failure`, matching exit status, normalized root or null, stable ordered created/preserved path arrays, suite `configured` booleans and missing paths, nullable `error_code` and safe `guidance`. Bound discovery output and omit raw rejected inputs. Use stable codes such as `ambiguous_magento_root`, `invalid_config`, `configuration_conflict` and `write_failed`. Missing optional stock suite inputs are findings; create derivable files and report unavailable suites without provisioning. Check dump presence and safety by metadata only at init. Require reviewed, tracked GraphQL inputs before running; document versioning explicitly.

### 4. Preserve internal layout and isolation

Keep project identity anchored at the canonical worktree. Include the selected application directory in dependency and application compatibility checks. Pass its real relative path through dependency preparation, including tracked local Composer packages. Preserve package relationships during the build. Keep the fixed `/app/src` execution layout used by Compose mounts, bootstrap, generated code and PHPUnit. A global search-and-replace of `src` would conflate the host directory, read-only `/src` mount and internal `/app/src` paths.

Map only selected application content into the execution source. Preserve required external project inputs separately in a reserved private area, with a validated mapping for project-relative files. Avoid double-copying the application or colliding with a different host `src/` tree. Verify local package materialization and relative dependencies for nested roots. Apply exclusions at the host root **before** copying, hashing or reading bytes, including root-layout secrets and runtime files under other discovered application roots. Account for `.` without including `.git`, host dependencies, unrelated applications or excluded state. Clear stale receiver files and recheck the selected inputs against the synchronized snapshot before use.

Use the same mapping for CLI arguments, run fingerprints, batch coverage, resume equivalence, diagnostics and reverse mapping of runner paths. Preserve canonical worktree/job locking, distinct scope databases, public lifecycle selectors and private report semantics. Keep `m2t.run` v1's nullable adapter field null on new GraphQL runs and record the resolved XML. Preserve old evidence readers.

### 5. Bind installation to selected inputs

Keep GraphQL's tracked-input checks, network restrictions and empty-test guard. Validate selected derivatives, then generate and revalidate effective XML, install PHP and environment inside the sandbox. Only the runtime receives scoped credentials. Update Compose's private alias, base URLs, downloadable domain, permitted hosts, Magento settings and probe together. Never permit an arbitrary endpoint from XML. Isolate the shared E2E rendering entry point so the existing E2E test template contract and loopback handoff remain independent of this project's key and hostname.

Replace fixed source assumptions in `m2t-phase-state.php`, `m2t-graphql-phases.sh` and installation generators with the selected paths and content identities. Bind baseline reuse to the root, dump, template, installation settings and endpoint policy. Treat incompatible prior receipts as unverified. Keep XML selection changes separate from database inputs; retain independent setup, DI, index and hygiene proofs. Recheck before declaring readiness. A mismatch cannot authorize destructive cleanup of another selection.

## Risks / Trade-offs

- [Versioned test material] Document the disposable-only boundary. Never place live settings, development keys or real customer data in derived files. Keep template bytes out of agent output.
- [Different host layouts] Test `src`, `.`, nested directories, colliding names and local packages with unreadable runtime files. Require identical effective selection and isolation across layouts.
- [Partial project or ambiguous discovery] Report static availability separately from execution. Stop before writing on unsafe or conflicting input. Test retries and simultaneous agents.
- [Consumer updates] Copies deliberately do not track upstream edits automatically. Review and merge changes to derivatives explicitly after Magento upgrades; init preserves user edits.
- [Independent release and benchmark evidence] Release scripts require a clean pinned fixture and verify the selection record. Use a reviewed initialized revision for that proof. Keep benchmark fixture identity and policy intact; prepare its disposable copy explicitly and flag incomparable inputs instead of silently changing budgets.

## Migration Plan

1. Ship matching CLI, init resources, agent guidance and runner as a breaking change. Announce the initialization requirement, removed selectors, private DNS change and stale-sandbox recovery. Keep the previous matched pair available for rollback.
2. Project owners run authorized `m2t init --json` once, using explicit root and source selectors where needed. Inspect the generated paths, configure an alternate test dump if needed, review key compatibility and commit only the approved test files. Other worktrees consume those files directly.
3. Remove old flags and environment settings from test invocations. Migrate maintained fixtures, benchmark preparation, CI log checks, release smoke and evidence verification. Never patch a pinned checkout during clean release proof. If a reviewed initialized revision is unavailable, report the blocked proof and withhold promotion.
4. Verify fresh and warm runs with positive test counts, migration failure behavior and isolation. Use only scoped, authorized recovery for incompatible old installations. To roll back, select the previous consumer revision and matching CLI/runner; preserve generated files and run history and avoid automatic database reuse across incompatible versions.
