# Contributing to M2T

M2T runs Magento tests in isolated Docker environments. A useful contribution can be as small as a reproducible example, a clearer instruction or a regression test.

## Choose a channel

- Ask setup and usage questions in [Discussions](https://github.com/rocker-code/m2t/discussions).
- Search [existing issues](https://github.com/rocker-code/m2t/issues) before [reporting a bug or proposing a change](https://github.com/rocker-code/m2t/issues/new/choose). Use English so others can find and reuse your report.
- Follow the [security policy](SECURITY.md) for suspected vulnerabilities, including leaks across worktrees or exposure of credentials.
- See [accessibility](ACCESSIBILITY.md) for guidance on reporting barriers. The [code of conduct](CODE_OF_CONDUCT.md) applies throughout the project.

## Submit a change

1. Fork the repository, clone your fork and create a branch from the latest upstream `main`. Keep each PR focused on one outcome. Discuss changes to CLI behavior or isolation guarantees before investing in a large patch.
2. Use synthetic data. Review your diff for private paths, tokens, Magento data, logs and local configuration. Never commit credentials or copy a real store into a test fixture.
3. Run the checks relevant to your change from the repository root. Add a regression test when fixing a bug. For documentation, preview the Markdown and follow changed links.
4. Open a pull request against `rocker-code/m2t:main`. Link the issue if one exists, describe the user-visible effect, and report what you tested and what you could not run. Review any AI-generated changes yourself. No AI tool is required.

## Local checks

| Area | Command | Requirements |
| --- | --- | --- |
| CLI and runner | `tests/run.sh` | Docker on Linux amd64. Builds local test images. |
| Installer | `python3 -m unittest discover -s tests/installer -p '*_test.py'` | Python 3, Git and GnuPG |
| Website | `python3 -m unittest discover -s tests/site -p '*_test.py'` | Python 3. See the [site preview instructions](README.md#open-source) for regeneration. |

These checks use test fixtures. Do not supply personal Composer credentials or release secrets to reproduce CI. If a check needs an unavailable tool, describe the limitation in the PR.

### Security checks

Require **`test`** from `runner-image` in branch protection. Pull requests (including forks) and pushes to `main` run digest-pinned Trivy after the existing checks. Tags and manual runs skip scanning. Review workflow and scanner changes against the trusted base branch, especially on forks.

For trusted revisions, also verify **`Magento compatibility`** and its 21 native checks (Unit, Integration, GraphQL, Static, REST, SOAP and Functional on three Magento lines). See [Magento compatibility](docs/wiki/Magento-Matrix.md) for required settings, fork validation, local reproduction and failed-job recovery.

To reproduce privately, use a clean disposable Linux checkout and Docker daemon. Run `bash tests/image-variants.sh --ci` and `python3 -B scripts/trivy_check.py`. The `--ci` option tags the same builds as `m2t-runner:dev` (PHP 8.4), `m2t-runner:php83-ci`, `m2t-runner:php85-ci` and `m2t-opensearch:ci`. The helper scans supported dependencies, secrets, infrastructure configuration and licenses in the checkout, plus vulnerabilities, secrets (including image configuration) and licenses in all four local images. It needs network access for the scanner and databases. A missing target, scan failure or invalid report fails `test`; check the local tags, Docker access and database availability, then rerun. Never post raw reports, scanner diagnostics, matches or source excerpts.

- Any secret, M2T vulnerability or failed infrastructure check blocks at every severity. Remove and rotate exposed credentials. Correct the problem or request explicit private security review via [SECURITY.md](SECURITY.md) before merge. There is no automated waiver.
- A dependency remains third-party in a fixture lockfile or image. A HIGH or CRITICAL fix candidate blocks while maintainers check vendor advisories, supported versions and affected Magento and M2T tests. Upgrade or remove the component when compatible. Escalate uncertain ownership or compatibility; document evidence if every fix conflicts with a supported version.
- Review all other warnings, including LOW, UNKNOWN, unrated, incompatible and unfixed issues, for reachability, exposure, mitigation and replacement. Escalate unacceptable risk privately before merge. Licenses are informational. The same policy covers existing and new findings.

The summary counts findings and limits examples. A clean scan cannot establish source safety or Magento compatibility. Keep code review, static analysis and runtime tests.

## Review and merge

A maintainer may need to approve a workflow run from a fork. Keep your branch up to date, resolve review conversations and wait for the required `test` check. Maintainers use squash merge, so write a title and description that make sense in the project history. A green check alone does not schedule a merge.
