<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="site/logo.svg">
    <img src="site/hero.png" width="170" alt="M2T">
  </picture>
</p>

# M2T

**Give your AI agent its own Magento environment.**

Keep debugging checkout while your agent runs Magento 2 tests in a separate Docker sandbox. Each Git worktree gets its own test data, so you can both work at the same time.

[Getting started](#getting-started) · [Task prompts](#task-prompts) · [Configuration](#project-configuration) · [Agent walkthrough](https://m2t.run/) · [Wiki](https://github.com/rocker-code/m2t/wiki/Home)

`Linux amd64` · `Docker` · `OpenCode` · `Codex` · [MIT](LICENSE)

## The problem

Checkout accepts a postcode made entirely of spaces. You have the customer's cart open in your browser. To reproduce the bug, your agent needs to change a shipping address and rerun the test. If you share a database, the agent could change the very cart you're inspecting.

## Built for AI agents

Give your agent a worktree and a task:

> Find out why checkout accepts a blank postcode. Add a regression test, show that it fails, then fix the validation and rerun the test. Tell me what changed and what you couldn't verify.

The agent chooses the tests. M2T prepares the environment and returns a short result. If a test fails, the agent can inspect the private log and report what went wrong.

## Isolation

![A developer's store and two agent sandboxes, each connected to a separate database](site/isolation.png)

| You · Local store | Agent A · Worktree A | Agent B · Worktree B |
| --- | --- | --- |
| Inspect the customer's cart | Test postcode validation | Test a new shipping rate |

Each integration sandbox has its own database and generated files. M2T can reuse compatible Composer dependencies across runs.

## How it works

1. **Prepare.** The agent locates Magento and checks which suites have the files they need.
2. **Run.** It runs the shipping address test in its worktree and confirms that a blank postcode slips through.
3. **Iterate.** It fixes the validator and reruns the test with both blank and valid postcodes.
4. **Dispose.** It reports the results and, with your approval, removes its integration instance. Compatible dependencies remain available.

## Features

| Task | What M2T provides |
| --- | --- |
| Run Magento tests | Existing [unit and integration suites](https://github.com/rocker-code/m2t/wiki/Daily-use) and a [strict types check](docs/wiki/Daily-use.md#check-one-php-file-for-strict-types) for a single PHP file |
| Test an API | Run [GraphQL](docs/wiki/GraphQL.md), [REST](docs/wiki/Daily-use.md#run-a-native-rest-test) or [SOAP](docs/wiki/Daily-use.md#run-a-native-soap-test) tests with synthetic store data |
| Check the storefront | Run a [guest MFTF test](docs/wiki/Daily-use.md#check-a-storefront-in-a-browser) in an isolated headless browser |
| Test trusted pushes | [GitHub Actions guide](docs/wiki/CI.md) and [consumer workflow](examples/github-actions/m2t.yml) tested with Magento 2.4.9 unit tests on a clean GitHub-hosted runner. |
| Test an external client | A local [E2E backend](docs/wiki/E2E.md) with a verified API endpoint |
| Check PHP and Composer | [Containerized tools and hooks](docs/wiki/PHP-tools-and-hooks.md), including `m2t exec -- php -v` |
| Investigate failures | Private logs, E2E status in JSON, [run history](docs/wiki/Run-history.md) and [sandbox SQL](docs/wiki/SQL-in-the-sandbox.md) |
| Review changes | [Git commands](docs/git/README.md) in the selected worktree, with project hooks |

By default, `m2t exec` runs project tools on a disposable copy without Git metadata. `--write` lets a tool read and edit your checkout, including local secrets. `--git` grants read-only access to Git metadata unless you also pass `--write`. Combine them only if you authorize changes to both files and Git state.

### Magento compatibility on main

The Functional row follows a product link from search results and checks the visible SKU. Each of the seven suites has a separate result for each Magento patch.

[![Representative Magento tests on main by patch and suite. Read the results table for text and runtime versions.](https://m2t.run/compatibility.svg)](https://m2t.run/#compatibility)

[Results table and runtimes](https://m2t.run/#compatibility) · [Current source run](https://m2t.run/compatibility-run.html) · [Workflow](https://github.com/rocker-code/m2t/actions/workflows/runner-image.yml)

These checks cover only the patches and selections shown. [Policy revision 2](skills/m2t-integration-tests/compatibility.md) selects profiles for Magento 2.4.7, 2.4.8 and 2.4.9, plain or with a valid `-pN` suffix. For example, `2.4.8-p4` and `2.4.8-p5` both select `m248`. A passing result for one patch covers only that patch. M2T 0.4.3 accepts only its exact fixture versions. Check [release availability](https://github.com/rocker-code/m2t/releases).

Pages refreshes on main pushes and hourly; cached images can lag. Compare run IDs. [Status and freshness rules](docs/wiki/Magento-Matrix.md#read-the-public-report)

## Task prompts

**Check a change**

> Use M2T to run the unit tests affected by my changes in this worktree. Report the test count, failures and anything you couldn't run. Leave the code unchanged.

**Investigate a failure**

> Review the last five M2T integration runs. Find the latest failure and explain whether it happened during setup or in a test. Summarize the evidence without pasting raw logs.

**Test an API change**

> Identify which GraphQL, REST or SOAP operations my changes affect. Use M2T to run the relevant tests with configured synthetic data and the minimum permissions needed. Report what ran, what failed and any missing prerequisites.

## Getting started

Paste one prompt into OpenCode or Codex.

**Install with your agent (recommended)**

```text
Follow https://github.com/rocker-code/m2t/blob/main/README.md to check whether M2T is installed. If missing, ask my permission and install it. If already installed, report its version without updating.
```

**Update with your agent**

```text
Follow https://github.com/rocker-code/m2t/blob/main/README.md to update M2T to the latest approved stable release. Report the previous and final versions or explain what blocked the update and what to do next.
```

> **Verify the installed version.** An empty download can leave the shell reporting success. Check the completion message, `m2t --version` and `m2t --help`. See the [anonymous installation results](docs/installation-global.md#anonymous-installation-and-update) or [recover a failed download](docs/installation-global.md#failures-migration-and-recovery).

### Prefer the terminal?

Use Linux amd64, Bash, Python 3, Git, curl, `flock` and coreutils. Catalog releases install and update the CLI, skills and verified image metadata without Docker or a Magento checkout. Tests and PHP tools need Docker Engine with Compose v2 at runtime. They pull missing images on use and verify cached digests. Standalone `m2t exec -- php -v` uses only PHP 8.4 (`php84`) by default. Historical releases such as `0.3.0-rc.4` still require Docker and pull both images during setup. No GitHub or GHCR login is required.

**Install**

```sh
curl -fsSL https://m2t.run/install.sh | sh
```

**Update**

```sh
curl -fsSL https://m2t.run/update.sh | sh
```

Both request GitHub Latest and require an approved stable release. Updates are manual.
Check the installed version first: [v0.4.2](https://github.com/rocker-code/m2t/blob/v0.4.2/docs/installation-global.md)
predates the catalog, pulls both images during setup and lacks automatic profile selection.

The [CI example](docs/wiki/CI.md) pins **experimental prerelease `0.3.0-rc.4`**. Use it only in disposable development and test environments with trusted code and dependencies. To try it locally, follow the [verified download instructions](docs/installation-global.md#verified-download-before-execution) and install with `--version 0.3.0-rc.4`.

### Check the installation

1. **Before either action**, check `command -v m2t` and `$HOME/.local/bin/m2t`. If needed, add `$HOME/.local/bin` to `PATH` and check again. Both must resolve to `skills/m2t-integration-tests/scripts/m2t` under `${XDG_DATA_HOME:-$HOME/.local/share}/m2t/active`. Read `version` and `revision` from that directory’s `manifest.json`. For a shadowed command, broken link, legacy installation or unknown version, stop and report the conflict. Follow the recovery guide before replacing anything.
2. **Install only if absent**, with permission. Report an existing version without updating. Update only on explicit request and record the previous version first.
3. **Verify each action.** Without `pipefail`, an empty download can leave the pipe status at zero. Require a successful exit and a fresh `m2t: install complete; version …; revision …` or `m2t: update complete; version …; revision …` from this run. Check the paths again, match the active version and revision to that line and the expected release, and run `m2t --help`. An old command can still work after failure. Report the final version or the failed stage and next action. If confirmation is missing, check availability and retry with the verified download. Open a new agent session to load the [M2T skill](skills/m2t-integration-tests/SKILL.md).

### Configure your project with AI

Since **0.4.4**, the global package supplies [m2t-setup](skills/m2t-setup/SKILL.md) alongside [m2t-integration-tests](skills/m2t-integration-tests/SKILL.md). After installation or an explicit update, open your Magento project in a fresh agent session and paste:

> Use the m2t-setup skill to configure m2t for this project.

Confirm unresolved root and PHPUnit choices and authorize file creation and Docker image preparation. The agent reports configuration, diagnostics and missing inputs. Tests are separate. If the skill is missing, check the [managed paths and recovery instructions](docs/installation-global.md#files-and-discovery) or use [manual configuration](#project-configuration). Pinning `0.4.3` restores the execution skill alone.

### Run your first unit test

Project configuration and testing are optional. Ask before creating project files.

1. In the target worktree, follow [Project configuration](#project-configuration) if the project is new or reports `project_not_initialized`. With a catalog CLI, `m2t init --json` selects the profile from the exact Magento version in the manifest and lock. Check `runtime.magento`, `runtime.profile` and `capabilities.unit.missing` before running the test.
2. Configure `$HOME/.composer/auth.json` locally for commands that need Composer dependencies, even on cache hits. Keep credentials out of the repository and chat.
3. Pick an existing unit test. Replace the example path below with its path relative to `magento_root`.

```sh
m2t unit app/code/Vendor/Module/Test/Unit/Model/PostcodeValidatorTest.php
```

Report which test ran, the result and the test count. The first run can take longer while M2T prepares dependencies. If preparation fails, use the reported stage and private log to [diagnose the problem](docs/wiki/Troubleshooting.md). After a [branch switch or interrupted download](docs/wiki/Troubleshooting.md#switch-branches-and-retry-a-download), recheck the selected runtime before retrying.

<details>
<summary>Try integration and GraphQL tests</summary>

Choose paths that exist in your project and check the selected suite's `missing` list first. For [GraphQL](docs/wiki/GraphQL.md), track the selected XML, installation configuration, reviewed template and a compatible synthetic SQL dump. REST, SOAP and Functional also use the GraphQL installation settings, template and dump. `init` never creates the dump. Without it, unit, integration and static tests can still run.

```sh
m2t test app/code/Vendor/Module/Test/Integration --filter Postcode
m2t graphql app/code/Vendor/Module/Test/ApiFunctional/GraphQl/AddToCartTest.php
```

For either suite, inspect a recorded run with `m2t runs show <id> --json`.

For an external client, use [E2E](docs/wiki/E2E.md) with its own adapter and loopback URL. PHPUnit GraphQL tests run separately and take no adapter.

</details>

## Project configuration

With explicit permission to create project files, run this in the target worktree:

```sh
m2t init --json
```

With a catalog CLI, init requires Docker and an exact Magento version covered by the [installed policy](skills/m2t-integration-tests/compatibility.md).
It checks the selected runner and services for available suites, downloads missing
images and reuses verified local images offline. A source checkout builds selected
M2T candidates. See the [runtime result and examples](docs/README.quickstart.md#init-results).

Review the two generated files before sharing them through version control:

- `.m2t/config.json` selects the Magento root and suite inputs.
- `.m2t/templates/env.php.template` contains a project-specific test key. Keep the same reviewed template across worktrees and CI. If lost, restore it from version control.

Look for `result: success` and `exit_code: 0`. Each suite's `configured` flag reports file availability. Check `capabilities.unit.missing`, then [run your first unit test](#run-your-first-unit-test). Initialization alone runs no tests.

For example, if Magento lives in `backend/magento`, this minimal configuration uses the default suite paths:

```json
{
  "version": 1,
  "magento_root": "backend/magento"
}
```

<details>
<summary>Multiple Magento roots, custom suites or missing inputs?</summary>

For `ambiguous_magento_root`, confirm the intended application before selecting it with `--magento-root`. On first setup, `--unit-config`, `--integration-config` and `--graphql-config` select reviewed XML files relative to their suites under `dev/tests`.

On failure, check `error_code`, `guidance`, `created` and `preserved` before retrying. Repeating `init` preserves existing settings. See the [configuration guide](docs/wiki/Configuration.md) for suite defaults and custom paths.

</details>

## FAQ

**Do I need a running Magento store?**

No. M2T starts the services required for the selected test in Docker.

**Do I need PHP or Composer on my machine?**

Both run in containers. You can check PHP with `m2t exec -- php -v` before configuring a project.

**Can two agents work at once?**

Yes. Give each agent its own Git worktree and allow enough CPU and memory for both environments.

**How do I clean up?**

Check `m2t status` first. When you're ready to discard the current worktree's integration instance, preview `m2t down --scope integration --dry-run`, then confirm `m2t down --scope integration` (`--yes` requires prior approval without a TTY). See [daily use](docs/wiki/Daily-use.md) for other scopes.

## Open source

M2T is [MIT licensed](LICENSE). See [NOTICE](NOTICE) for third-party terms and the [changelog](CHANGELOG.md) for release history.

[Ask a question](https://github.com/rocker-code/m2t/discussions) · [Report a bug or suggest a feature](https://github.com/rocker-code/m2t/issues/new/choose) · [Report a vulnerability privately](SECURITY.md)

[Contributing](CONTRIBUTING.md) · [Code of conduct](CODE_OF_CONDUCT.md) · [Accessibility](ACCESSIBILITY.md)

[Development](docs/wiki/Development.md) · [Command reference](docs/wiki/Commands.md) · [Troubleshooting](docs/wiki/Troubleshooting.md)

<details>
<summary>Preview and publish the project site</summary>

The [agent walkthrough](https://m2t.run/) is available in 16 languages. Edit the HTML templates and JSON translations in `scripts/site/`. From the repository root, regenerate the pages and sitemap, check them, and serve `site/` locally:

```sh
python3 scripts/site/render.py
python3 -m unittest discover -s tests/site -p '*_test.py'
python3 -m http.server 8000 --bind 127.0.0.1 --directory site
```

Open <http://127.0.0.1:8000/>, <http://127.0.0.1:8000/pt-br/> or <http://127.0.0.1:8000/es/>. The root follows your saved choice or browser preferences. Choose English in the language menu to stay at the root.

Stop the server with Ctrl+C. Commit the generated files with their sources. Local generation works offline, omits the version link and marks live results unavailable. The full results table, README image and source-run destination are generated only during Pages packaging. Keep those deployment outputs out of Git.

With GitHub Actions selected in **Settings → Pages**, the [Pages workflow](.github/workflows/pages.yml) publishes the static files and licenses in `site/` on pushes to `main` and hourly from `main`. Pull requests, tags and pushes to other branches do not deploy the site.

During packaging, `python3 scripts/site/render.py --pages` checks GitHub Latest against the installer's release metadata and approval rules. If the lookup fails or the release is ineligible, the build omits the link. The next successful build with an approved stable release restores it or updates it to the new tag. This check does not download the package or verify installation.

The same lookup enables the project setup prompt only for an approved stable release at least `0.4.4`. To preview that state offline without publishing, copy `site/` to a temporary directory and render the eligible pages there:

```sh
preview=$(mktemp -d) || exit 1
cp -R site/. "$preview/"
python3 -B - "$preview" <<'PY'
from pathlib import Path
import runpy, sys
site = runpy.run_path('scripts/site/render.py')
for path, html in site['pages']('v0.4.4'):
    (Path(sys.argv[1]) / path.relative_to(site['SITE'])).write_text(html, encoding='utf-8')
PY
python3 -m http.server 8000 --bind 127.0.0.1 --directory "$preview"
```

Allow an hourly refresh cycle for changes to Latest. Delayed or skipped runs and failed deployments can leave the previous site online longer. After 60 days of inactivity in a public repository, GitHub disables scheduled runs; re-enable the workflow in Actions to resume them.

The local preview omits `/install.sh` and `/update.sh`. Run `python3 scripts/render-bootstrap.py` after changing the bootstrap and commit both outputs under `scripts/`. Pages regenerates them, rejects differences and copies them to the domain root when packaging. Keep those copies out of `site/` in Git.

</details>
