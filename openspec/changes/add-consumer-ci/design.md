# Design

## Context

The partial example at `4747877` predates the revised [issue #94](https://github.com/rocker-code/m2t/issues/94) and the 16-locale renderer on `f7f2fa0`. After the merge, the installer selection is still empty, the guide is in Portuguese and only three catalogs contain the CI block. The CLI's public success summary contains an execution ID, duration and log path, but no test count (`skills/m2t-integration-tests/scripts/lib/output_capture.sh`).

On 2026-12-27 GitHub listed zero assets for both public releases (`v0.2.2`, `v0.1.0`) and both drafts (`v0.3.0`, `v0.3.0-rc.1`). No usable public pin was identified. Anonymous installation, image pulls and hosted acceptance remain blocked. The README's separate public install/update warning still applies.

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
| 1a. Setup and success | YAML preflight, installer, PATH, private report | Extend `tests/ci/consumer_test.py` with unsupported platform, unreachable Docker, wrong Compose, missing Python, bad pin/identity, later-step CLI, positive and missing/invalid/zero reports. Reuse `tests/installer/bootstrap_test.py`. | pending |
| 1b. Real consumer | Copied YAML with pinned official release | Clean GitHub Actions: no installer/registry credentials or preloaded M2T images, both digest pulls, real existing unit selection without dump, positive count, exit 0 and cleanup. | blocked: public assets |
| 2. Failure survives cleanup | Unit status and always-run cleanup | Simulate assertion, cleanup failure alone and combined, and foreign state in `consumer_test.py`; reuse `tests/cli/unit.bats`. Hosted failing assertion must show observed CLI exit, failed job and cleanup. | local pending; hosted blocked |
| 3. False success | Selection and result reporting | Reuse `tests/runner/unit.bats` EMPTY/SKIP. Extend offline workflow checks for both 64 exits. Smoke real CLI and workflow step with unmatched filter and skipped-only fixture separately; each must fail with 64 through cleanup. | pending; installed proof needs release |
| 4a. Secret boundary | Trusted checkout, setup and cleanup | Offline sentinel, modes, missing/malformed/non-object JSON, no secret in output or later steps, no uploads/cache and untouched foreign files. Hosted cold missing-secret job must stop before tests and clean up. | local pending; hosted blocked |
| 4b. Fixed auth prerequisite | Installed `m2t unit` before cache lookup | Reuse `tests/cli/vendor.bats`, extend `tests/cli/unit.bats` as needed. Smoke with no file cold, populate and confirm a warm hit with valid private auth, then omit only the owned file and repeat unchanged. Both missing-file attempts must exit 70 before vendor/test activity without disclosure. | pending; installed proof needs release |
| 5a. Guide and destinations | README, Wiki index, English guide, one YAML | Preview Markdown, verify setup and suite inputs against CLI, check tracked targets at candidate revision and follow both links on every rendered route. | pending |
| 5b. Localization and layout | Template, 16 catalogs and generated pages | Extend `tests/site/render_test.py`, regenerate twice, verify clean output, complete translations, prompts and navigation. Check focus, activation and wrapping without JS at 1440×900 and 390×844 across locales. Capture representative desktop/mobile views including Arabic and Hebrew RTL. | pending |

For the PR, tie each result to the tested revision and workflow copy with substitutions, sanitized run references, runner/resources, pinned version and revision, anonymous install and image digests, suite, executed count where available, stage, CLI exit, cleanup and job conclusion. Separate injected exits from observations and list untested alternatives. Include link results and actual layout evidence. Recheck affected proofs after edits.
