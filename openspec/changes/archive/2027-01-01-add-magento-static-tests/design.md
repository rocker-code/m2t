# Design

## Context

See [proposal](proposal.md) and the [CLI contract in #124](https://github.com/rocker-code/m2t/issues/124). At `cc00703de880b79204e1ea2d31c24622fd7ec130`, `unit` already handles verified runner selection, dependency reuse and private execution. Its path parser requires a test path, and its executable-count guard cannot prove that a static test inspected any source. `exec` alone does not verify test identity.

The producer contract is [fixture #1, merged by #3](https://github.com/rocker-code/m2t-magento-fixture/pull/3), pinned by `tests/live/matrix_cell.py` to `0216215efa40e9216d97b117c570850beca24b7b`. Source and lock inspection at that commit established these inputs; live outcomes remain pending.

| Store directory | Exact Magento / profile | Runner / PHPUnit | PHPCS / Magento coding standard / Allure PHPUnit |
| --- | --- | --- | --- |
| `magento-2.4.7` | 2.4.7-p10 / m247 | php83 / 9.6.15 | 3.8.1 / 33 / 2.1.0 |
| `magento-2.4.8` | 2.4.8-p5 / m248 | php84 / 10.5.45 | 3.11.3 / 36 / 3.1.0 |
| `magento-2.4.9` | 2.4.9 / m249 | php85 / 12.5.14 | 3.13.5 / 40 / 3.2.0 |

All three `dev/tests/static/phpunit.xml.dist` files declare `PHP Coding Standard Verification` with `testsuite/Magento/Test/Php/LiveCodeTest.php` and `./framework/bootstrap.php`. They also declare `XML Coding Standard Verification` for a different test. The PHP rule uses the native added-file list; `framework/autoload.php` requires PHPCS even though this method does not run a PHPCS scan. PHPUnit 9 uses an extension element; the later configurations use extension bootstraps. Keep native paths, constants and extensions. The fixture versions describe test evidence only; other projects supply their own locks.

## Goals / Non-Goals

**Goals:** Give an initialized project a small service-free check with explicit input, bounded diagnostics and reproducible failure evidence. Extend existing verification and reporting without changing their trust boundaries.

**Non-Goals:** No project schema migration, guessed Git diff, edition switch, mutable shared input list, dependency installation on the host, generic PHPUnit argument forwarding or new release channel.

## Decisions

### 1. Select a suite and one file explicitly

Use `m2t [--worktree <root>] static [--testsuite <name>] [--junit <new-host-file>] <Magento-relative-file.php>`. Example after initialization:

```text
m2t --worktree <root> static --testsuite "PHP Coding Standard Verification" app/code/Magento/Store/Model/StoreDimensionProvider.php
```

Dispatch in `cli.sh`; keep command-specific parsing separate from `unit`. Use the existing initialized root resolver and safe bounded reads in `project.py`. Validate Static inputs only for this command, leaving the v1 `SUITES` iteration, fixed selection fields, init capability inventory and E2E consumers intact. Verify the XML and target digests again in the filtered snapshot. Reject unsafe XML, noncanonical or linked inputs, list delimiters and unsupported selection syntax. Preserve spaces and Unicode as literal argv. Require exactly one matching suite with the native PHP test file; accept a renamed counterpart. Reject ambiguous suite syntax, XML-only suites and arbitrary filters. Defaulting to a whole named suite would involve several tools with different input conventions and could yield misleading zero-file passes.

### 2. Reuse the service-free execution boundary

Factor the shared preparation and cleanup path in `cmd_unit.sh` and `php_runtime.sh` into small functions with explicit command-specific inputs. Keep the packaged host library inventory stable where possible. The existing internal `unit` environment lock serializes access to the same isolated runner and read-only vendor mount. Keep Static distinct in receipts, stage names, selected config, scratch files and reports. Avoid adding a persistent environment type solely for this selection. Preserve Unit's own options, report destination semantics and exit behavior.

Reuse `project_images.py`, `dependency_store.py`, `m2t-sync` and `m2t-verify-suite` for current manifest, lock, image, platform and installed versions. Use the service-free snapshot branch with Static digest checks, without requiring Unit XML or applying integration overrides. Only the copy helper sees the read-only checkout. Start the unprivileged native process with fresh scratch, no application services, credentials, Docker socket or host write access. Reconcile the prior invocation before clearing scratch. Preserve the normal owned runtime and cache locally; dispose of each matrix job's private environment through its existing ownership boundary.

### 3. Prove effective selection before trusting an assertion

Use a small runner entry point under `runner/bin/` and the project's own static working directory, XML and locked PHPUnit. Verify actual bootstrap, PHPCS autoload, configured extensions and native helpers are usable before testing. Run a preflight in the isolated runner under the project bootstrap. Create only `testsuite/Magento/Test/_files/changed_files_m2t.added.txt` in scratch, containing one root-relative path and newline. Reject pre-existing matches of `changed_files*.added.*`, unsafe parents and conflicting input. Do not consult host Git.

`Magento\TestFramework\Utility\AddedFiles` delegates to `FilesSearch`, which prefixes each line with `BP/`. Require the native list to resolve to exactly the selected readable regular `.php` file. Check `Php/_files/blacklist/strict_type.txt` using Magento's list semantics: the three fixtures have comment-only lists; unresolved nonempty rules, excluded files or changed inputs cannot establish coverage. Verify selection integrity through execution. Run PHPUnit with the literal suite and a fixed anchored class/method filter for `Magento\Test\Php\LiveCodeTest::testStrictTypes`, without a positional PHPUnit path that could bypass suite selection. Leave the assertion to Magento.

The native method checks the selected contents for `strict_types=1` and calls `assertCount(0, ...)` on violations. Even an empty input can therefore produce 1 case / 1 assertion. Pair the positive proof with a controlled negative: in a separate disposable pinned checkout remove the single declaration from `app/code/Magento/Store/Model/StoreDimensionProvider.php`, run the same command and verify exit 1 plus the native missing-declaration failure naming that file. Restore only the known edit in `finally`, verify bytes and Git state and rerun clean. Never inject into the developer checkout, change the native assertion or count the negative as a passing matrix cell.

### 4. Reconcile outcome and evidence

Use a fresh private report outside the snapshot for each execution. Extend existing JUnit validation where compatible; enforce Static's exact identity, one leaf, one assertion, matching group totals and outcome. Reject stale, linked, oversized, malformed, skipped, incomplete or contradictory reports. Classify a verified failure only when process and native failure agree; require the expected file and rule for the controlled violation. Extract only trusted identifiers from the selection and a fixed diagnostic. Never echo arbitrary failure text.

Use `output_capture.sh`, `m2t_cli_exit` and `logs.py` for `static-…` execution IDs, worktree association, stage, duration, private log and final status. Bind the effective input and rule to the private execution for the matrix verifier. Expose optional JUnit atomically to a fresh destination outside the worktree, with safe parents and no overwrite even on a race. Keep machine-readable identity in JUnit and the established v1 public result. Keep native output out of summaries.

| Evidence | Bounded stderr example (receipt details abbreviated) | Exit |
| --- | --- | --- |
| Verified success | `M2T: passed \| testStrictTypes \| 1 executed, 1 assertion \| execution <id> …` | 0 after finalization |
| Empty | `No matching tests ran. Check the selected static target.` | 64 |
| Missing config | `Static configuration missing. Restore dev/tests/static/phpunit.xml.dist.` | 78; retain distinct vendor/platform codes |
| Execution or inconsistent evidence | `Static execution failed. Check the private log.` | Native nonzero or nonzero evidence error |
| Verified violation | `testStrictTypes failed: app/code/Magento/Store/Model/StoreDimensionProvider.php is missing strict_types=1.` | Native 1 |

### 5. Extend the existing matrix once

Use `tests/live/native-suites.py` for the fixed source, CLI invocation and JUnit verification. Reuse `matrix_cell.py`'s disposable fixture, candidate `init --json`, catalog checks and before/after selection checks. Init prepares the selected store's configured images; the Static process needs only its selected runner. No additional variants or service starts. Verify the private Static receipt, effective file, runtime and fresh report independently. Map the validated selection to `static`/`Static`, 1/1 in the existing registry; no raw paths or new fields in v1. Match runner-only services in `matrix_gate.py` and keep all other suite requirements. Surface a safe expected-line/runtime correction for a mismatch.

Add one suite axis entry in `runner-image.yml`, preserving trusted triggers, secret isolation, bounded concurrency, independent retries and always-run cleanup. The gate derives twelve unique jobs and rejects stale or replayed attempts. `scripts/site/results.py` already iterates that registry for the README image and site. Supply `matrix_static` in all 16 catalogs and regenerate offline outputs together. Use the existing verified main snapshot for actual states, including unavailable, failed and stale cells.

## Risks / Trade-offs

- **False green from empty inputs or missing tools** → Validate effective lists and installed dependencies, prove S2 and refuse unsupported layouts. No full-suite assurance.
- **Contention and duplicated work** → Serialize only the shared local environment. Measure cold/warm setup, execution, cleanup, output bytes and three added job durations; retain the single candidate build and existing parallelism cap.
- **Private data and interrupted runs** → Restrict report writes, preserve failure through cleanup, retain private evidence and block uncertain reuse. Keep public output bounded and test with synthetic secrets.
- **Package drift** → Verify installed and checkout commands, runner image fingerprint and previous releases. If adding packaged files, preserve historical inventories and regenerate both distribution scripts.

## Migration Plan

The issue contract precedes job wiring. Prove the command and controlled failure on disposable fixtures, then enable the reviewed registry and reports together with real proof for all three lines. Retain required hosted verification before delivery. Roll back the command, runner, registry, workflow and generated views together if necessary. Preserve private evidence, previous package compatibility and the nine existing checks.
