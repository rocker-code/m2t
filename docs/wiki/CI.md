# Run Magento unit tests in GitHub Actions

**Hosted validation pending.** The [workflow YAML](https://github.com/rocker-code/m2t/blob/main/examples/github-actions/m2t.yml)
pins [M2T 0.3.0-rc.4](https://github.com/rocker-code/m2t/releases/tag/v0.3.0-rc.4),
an experimental prerelease for disposable development and test environments only.
Use reviewed Magento code and trusted dependencies. Anonymous installation, both
image pulls and the consumer workflow’s success and failure cases still need
verification on a clean GitHub-hosted runner.

## Prepare the project once

1. From the repository root with M2T installed, run `m2t init --json`. Review
   `magento_root` (default `src`) and commit `.m2t/config.json` and
   `.m2t/templates/env.php.template` together. Keep the generated test key;
   never commit a production key or a development `env.php`.
2. Check `capabilities.unit.missing`. Restore any listed files or correct the
   configured paths. `configured` checks file presence only. Under `magento_root`,
   track the Magento sources, `composer.json`, `composer.lock`, the unit XML
   (default `dev/tests/unit/phpunit.xml.dist`), its bootstrap and the selected
   tests. Check filename case and read access for the container user. Unit
   tests need no database dump.
3. Protect the target branch. Require review of the workflow, Magento code,
   dependencies, Composer plugins and scripts. Code with Docker access can
   read the credentials. Never run unreviewed commits or fork PRs with this secret.
4. In **Settings → Secrets and variables → Actions**, add `COMPOSER_AUTH_JSON`.
   Supply the complete Composer JSON object with least-privilege read access to
   `repo.magento.com` and any other private repositories. M2T checks the file
   before looking up dependencies, **even on a warm vendor cache**.

## Copy the workflow

Save the linked YAML as `.github/workflows/m2t.yml` in the Magento repository.
Keep `M2T_VERSION: '0.3.0-rc.4'` and the installer’s `--version` argument.
The version must be exact, quoted and without a leading `v`. An empty value
stops the job before download. Adapt these two project settings before pushing:

| Value | Replacement |
| --- | --- |
| `main` | Your protected branch. Keep the push trigger, read-only checkout and `persist-credentials: false`. |
| `app/code/Vendor/Module/Test/Unit` | An existing unit directory or file relative to `magento_root`. For `src/app/code/...` with the default root, omit `src/`. |

Use a fresh, disposable GitHub-hosted VM for each job. The example checks Linux
amd64 (`ubuntu-24.04`), Docker Engine access without sudo, Docker Compose v2
and Python 3. It also uses Git, Bash, curl, jq, flock and GNU coreutils. Allow
HTTPS to m2t.run, GitHub, GHCR and Composer sources. PHP and Composer run in
Docker. No AI agent or interactive setup is required.

Check `df -h`, `nproc` and `free -h` when sizing the runner. Allow disk for both
images, the Magento snapshot, vendor and caches. Measure peak CPU and memory
during dependency installation and PHPUnit before increasing parallelism.
Service-based suites also need database space and roughly 1.5 GB of RAM per
idle instance, plus memory for the running tests.

## Read the result

- **Installation:** The [official installer](https://github.com/rocker-code/m2t/blob/main/docs/installation-global.md)
  verifies the package and pulls the runner and OpenSearch images by digest.
  Check release assets and anonymous registry access on failure. The job checks
  this run’s completion message against the active version, revision and CLI
  path, runs `m2t --help` and adds the bin directory to `GITHUB_PATH`.
- **Credential setup:** Only this step receives the secret in its environment.
  It creates `$HOME/.composer/auth.json` (0600, directory 0700) in a private
  temporary home. Missing or invalid JSON fails setup before PHPUnit. Check
  the secret name and format without printing its value.
- **Unit tests:** The step waits for `m2t unit --junit "$report" app/code/Vendor/Module/Test/Unit`.
  A nonzero CLI exit fails the step with the same code. After exit 0, the step
  counts JUnit test cases, excluding skipped and incomplete cases. Missing,
  malformed or empty evidence fails the step. Example output:
  `m2t unit: 2 tests executed (exit 0)`.
- **Cleanup:** The final step runs even after failure. It checks the temporary
  home’s identity before removing it, including credentials, private logs and
  XML. Cleanup failure fails the job and leaves earlier step results visible.
  M2T discards the unit scratch copy. VM disposal removes residual Docker state,
  including after abrupt termination. Avoid global cleanup, debug tracing and
  uploads or caches of private files.

### What has been tested

**Local installation:** Anonymous installation on Linux succeeded for `0.3.0-rc.4`
at revision `11eb08a24b0470edf9af65883657ec349f0b8e6b`. The official installer
verified both image digests. The check used fresh `HOME` and `DOCKER_CONFIG`
directories with existing Docker storage. Cold image pulls and the default
stable install and update paths remain unverified.

A **local source CLI** run at `f7f2fa0` used Magento 2.4.9 and PHPUnit 12.5.14
without a GraphQL dump. These observations apply to that fixture:

| Unit selection or setup | CLI exit | What to check |
| --- | --- | --- |
| Six tests passed | 0 | Require a positive count and successful cleanup in CI. |
| Failed assertion | 1 | Rerun the same selection locally and inspect the failure privately. |
| Unmatched filter or skipped-only selection | 64 | Check the path, filter and skip conditions. Invalid arguments can also return 64. |
| Fixed auth file missing, cold and warm | 70 | Restore the file before retrying. Other vendor failures can also return 70. |

**Offline workflow simulation:** `python3 -B tests/ci/consumer_test.py` uses
PyYAML, Bash, jq and stand-ins for Docker, the download and the CLI. It checks
the illustrative success above, injected exits 9 and 64, and setup exit 1 for
an absent or malformed secret. A setup exit is separate from the CLI status.

For hosted validation, record the runner and resources, release and revision,
both anonymous pulls, selection, count, stage, exit, cleanup and job conclusion.
Keep sanitized run links for success without a dump, a failed assertion and a
cold missing-secret run.

## Other suites (untested in this workflow)

Use one suite per job. Adapt the command, report path and diagnostic labels;
keep `--junit "$report"`, the status check and the positive count check. Review
that suite’s `missing` list and commit its fixtures. Before removing the home,
add an `if: always()` step to tear down only the sandbox this job attempted
to create. Preserve the original failure if teardown also fails.

- **Integration:** `m2t test app/code/Vendor/Module/Test/Integration`. Under
  `dev/tests/integration` in Magento, track `phpunit.xml.dist` and
  `etc/install-config-mysql.php.dist`. No dump is needed. On the dedicated VM,
  use `m2t down --scope integration --yes`.
- **GraphQL:** `m2t graphql <path>`. Under `dev/tests/api-functional` in Magento,
  track `phpunit_graphql.xml.dist` and `config/install-config-mysql.php.dist`.
  Only this suite requires a compatible synthetic SQL dump (`db/dump.sql` at the
  repository root by default) and matching test key in the reviewed template.
  `init` never creates the dump. Never use customer data. Set a unique job-wide
  `M2T_SANDBOX_ID` per run, job and attempt. Pass `--sandbox-id "$M2T_SANDBOX_ID"`
  to `graphql` and run `m2t down --scope graphql --sandbox-id "$M2T_SANDBOX_ID" --yes`
  with the same token. See the [GraphQL guide](https://github.com/rocker-code/m2t/blob/main/docs/wiki/GraphQL.md).
