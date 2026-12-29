# First use

From an existing Magento project, check `m2t --help`, `m2t doctor` and `m2t exec -- php -v`. With permission for initial setup, run `m2t init --json`. Review the generated files and `capabilities.integration.missing`. Replace this illustrative directory with existing integration tests under your Magento root:

```sh
m2t test app/code/Vendor/Module/Test/Integration
m2t runs --limit 5
m2t status
m2t down --scope integration --dry-run
```

The first test may pull or build images, prepare vendor, start services, sync the worktree and install the test application. Compatible reruns can skip work but still refresh code and verify readiness. Suite cleanup may reinstall data. Historical [timings](https://github.com/rocker-code/m2t/wiki/Resources-and-measurements) vary by hardware and project. Keep the ID and verify the terminal result and count before reporting success.

Reuse the environment while working. Only after approving the preview, confirm `m2t down --scope integration` interactively or add `--yes` without a TTY. Unscoped `down` also selects tool, unit and GraphQL jobs. Shared dependencies remain.
