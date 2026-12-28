# Design

## Context

The partial example at `4747877` predates the revised [issue #94](https://github.com/rocker-code/m2t/issues/94) and the 16-locale renderer on `f7f2fa0`. After the merge, the installer selection is still empty, the guide is in Portuguese and only three catalogs contain the CI block. The CLI's public success summary contains an execution ID, duration and log path, but no test count (`skills/m2t-integration-tests/scripts/lib/output_capture.sh`).

On 2026-12-27 GitHub listed zero assets for both public releases (`v0.2.2`, `v0.1.0`) and both drafts (`v0.3.0`, `v0.3.0-rc.1`). The subsequent RC4 release enabled the consumer checks below. The README's separate stable install/update warning still applies.

## Goals / Non-Goals

**Goals:** Exercise the installed CLI from a trusted Magento checkout. Keep workflow, documentation and generated pages independently testable offline.

**Non-Goals:** Publishing releases, changing producer pipelines, certifying every suite or extending the CLI. Require a reproduced CI impediment before considering a targeted fix.

## Decisions

1. Keep `examples/github-actions/m2t.yml` outside active workflows. Trust only pushes to a reviewed protected branch, with `contents: read` and no persisted checkout credentials. Require reviewed Magento code, plugins and dependencies. After checkout, explicitly check the Linux amd64 platform, Docker daemon, Compose major version 2 and Python 3. Fail before download or secret use with the missing prerequisite. Runner labels alone do not verify these conditions.
2. Follow the verified download in `docs/installation-global.md` with exact `--version`, fresh completion, active path/manifest identity and CLI help checks. Export the bin directory via `GITHUB_PATH`. Until an approved public package and its approval record exist, reject the unset pin before download. Set a literal version for hosted verification and keep it only on proof. Floating latest, authenticated pulls and source builds could hide distribution failures.
3. Use a fresh private HOME, XDG paths and clean Docker configuration on a disposable runner. Pass the secret only through the setup step environment. Validate a JSON object, create the directory (0700) and file (0600) exclusively, disable tracing and keep values out of argv, later environments, logs, caches and artifacts. `cmd_unit.sh` calls `m2t_vendor_preflight` before `m2t_ensure_vendor`. Distinguish the workflow rejecting absent/invalid input from the CLI rejecting an absent file (70), including after warming the same dependency revision.
4. Run `m2t unit` synchronously with `--junit` targeting a fresh private path under the job HOME. Record and return the exact CLI status before any reporting failure can mask it. `runner/bin/m2t-unit` checks for executable tests; `cli.sh` documents 64. On zero, follow `tests/live/unit.sh`: count actual `testcase` elements excluding skipped and incomplete cases, ignoring suite totals. Report only the count and status; fail safely on absent, invalid or empty evidence. Keep raw XML and logs private. A summary string or a simulated count cannot prove execution.
5. Always run guarded cleanup after success, setup failure or test failure, including partial preparation. Check ownership, path and directory identity before removing only the job HOME and its contents. Keep the primary failed step and surface cleanup errors even after success. Rely on M2T scratch cleanup and disposable VM teardown for residual Docker state. Preserve unrelated files, containers and shared caches. Document targeted teardown for persistent suite variants.
6. Link directly to tracked `docs/wiki/CI.md` and the YAML so discovery does not depend on Wiki publication. Extend the existing Features markup, link styles and catalog keys (`ci_title`, `ci_text`, `ci_guide`, `ci_yaml`). `scripts/site/render.py` now exposes `Locale.route`; use the route inventory in `tests/site/render_test.py`. Check each label against its own catalog before fallback. Counting distinct strings cannot prove coverage. Preserve prompts, navigation and directionality.

## Risks / Trade-offs

- Simulation misses hosted runner behavior. Require a clean anonymous install with both release digests (runner and OpenSearch), plus real consumer runs. Keep all CI status copy conditional until proved, independently of public install/update qualification.
- Hosted testing needs an authorized trusted project, dependencies, fixture selections and secret. If unavailable, record the missing input and retain pending tasks. Never substitute local or earlier results. A missing public package does not authorize a release.

## Test preflight

Check the relevant project policies (`AGENTS.md`, `CONTRIBUTING.md`, `.github/workflows/runner-image.yml` at `f7f2fa0`) and current develop guidance before Apply. Run focused offline checks first. `tests/ci/consumer_test.py` unpacks a fixed step list and simulates plain success text: adapt the fixtures to the revised order and private reports. The repository `test` job discovers `tests/site`, installer tests and Bats; run the consumer test explicitly. No shared CLI defaults or publishing workflow changes are planned.

Before Docker or hosted runs, confirm test discovery, tools, isolated fixture ownership and disposal, available disk/CPU/RAM and actual checkout. `tests/run.sh` mounts this worktree at `/code:ro` and uses shared dev image tags; serialize conflicting builds. For Magento, verify the reviewed consumer SHA, `magento_root`, committed project files, unit XML/bootstrap, test paths and lock-compatible PHP, Composer dependencies and PHPUnit inside the selected image/environment. Use disposable test data, private job state and an isolated Docker environment. Record the released identities and actual cold/warm state. Stop affected runs on missing prerequisites.

## Evidence matrix

| #94 scenario / risk | Implementation | Proving check | Evidence |
| --- | --- | --- | --- |
| 1a. Setup and success | YAML preflight, installer, PATH, private report | `tests/ci/consumer_test.py` and `tests/installer/bootstrap_test.py` | Passed offline, including wrong platform, Docker, Compose, Python, missing pin, identity mismatch and missing, invalid or empty evidence. |
| 1b. Real consumer | Copied YAML with pinned official release | [Hosted unit job](https://github.com/rocker-code/m2t-magento-fixture/actions/runs/52394687789/job/162067765470) | Anonymous install and both pulls passed. Six Magento tests executed without a dump, CLI exit 0, job passed. |
| 2. Failure survives cleanup | Unit status and always-run cleanup | `consumer_test.py`, `tests/cli/unit.bats`, [hosted assertion](https://github.com/rocker-code/m2t-magento-fixture/actions/runs/52394687832/job/162070562558) | CLI exit 1, job failed. Offline checks also covered cleanup errors alone and with an injected exit 9, and protected foreign state. |
| 3. False success | Selection and result reporting | `tests/runner/unit.bats`, [unmatched filter](https://github.com/rocker-code/m2t-magento-fixture/actions/runs/52394687832/job/162070510447), [skipped only](https://github.com/rocker-code/m2t-magento-fixture/actions/runs/52394687832/job/162070512458) | Both jobs failed with CLI exit 64. Direct installed CLI and local workflow step independently retained 64 for both selections through cleanup. |
| 4a. Secret boundary | Trusted checkout, setup and cleanup | Offline sentinel, modes and JSON checks; [cold missing secret](https://github.com/rocker-code/m2t-magento-fixture/actions/runs/52394687832/job/162070592874) | Job failed in credential setup with exit 1. Test step skipped. |
| 4b. Fixed auth prerequisite | Installed `m2t unit` before cache lookup | `tests/cli/vendor.bats`, `tests/cli/unit.bats`, local RC4 smoke | Missing file cold and after confirmed hit: exit 70 before image use, vendor lookup or PHPUnit. Cache catalog unchanged, no prompts or leaks observed. |
| 5a. Guide and destinations | README, Wiki index, English guide, one YAML | Markdown preview and `tests/site/render_test.py` | Links checked on all 16 routes. Both GitHub destinations intercepted with the tracked files at `d9402d6e120bee7d504115aff3d278d35edfd8ae`. |
| 5b. Localization and layout | Template, 16 catalogs and generated pages | Repeat render, site tests, Chrome without JavaScript at 1440×900 and 390×844 | Identical output, 32 views and 64 keyboard activations passed, including focus, fit and RTL. Desktop/mobile captures retained for English, Arabic, Hebrew, German and Brazilian Portuguese. |

The [fixture commit](https://github.com/rocker-code/m2t-magento-fixture/tree/6b1d1ae30ddd9117764ea36a6ceccfc9606c65e2) used the example from `b9cb6dd5d1805a8369c763b85d737560949c5566` with branch `ci/m2t-validation` and `app/code/Magento/Store/Test/Unit/App/Config/Source/InitialConfigSourceTest.php`. Extra fixture steps recorded runner state and verified pulls. The [negative controls](https://github.com/rocker-code/m2t-magento-fixture/actions/runs/52394687832/attempts/3) exercised deliberate failures. Two initial public downloads failed for unknown reasons; rerunning just those jobs on the same SHA reached the expected failures. All five jobs cleaned up successfully, uploaded zero artifacts and showed no observed credential leaks.

GitHub-hosted Ubuntu 24.04.5 amd64, 4 CPUs, 15 GiB RAM, 85–88 GiB free, Docker 28.0.4, Compose 2.38.2, Python 3.12.3. No preloaded M2T images or fixture dump. The official installer activated [0.3.0-rc.4](https://github.com/rocker-code/m2t/releases/tag/v0.3.0-rc.4) at `11eb08a24b0470edf9af65883657ec349f0b8e6b`. Both anonymous pulls matched the release:

- `ghcr.io/rocker-code/m2t-runner@sha256:1b7beb8290ff9466fe2dab113d3f701714178f8c783512ff8af369246461037a`
- `ghcr.io/rocker-code/m2t-opensearch@sha256:9593eebea1cb7c7965d82f8c7e3a13f342f2eaf4c70fc7108283280fbe615cc5`

The separate local installed-CLI smoke simulated only installation transport, using the byte-identical published package and verified runtime image ID. The same Magento 2.4.9 Store selection ran cold and on a confirmed hit (six tests, 18 assertions, six warnings each); the intentional assertion exited 1. Missing workflow secret exited 1 during setup. Integration and GraphQL remain documented alternatives.
