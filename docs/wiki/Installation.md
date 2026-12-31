# Installation

**Public installer pending validation.** At the #98 review GitHub Latest (`v0.2.2`) had no package or release metadata. Default install and update will fail until a compatible stable release exists. Anonymous stable installation and update still need verification.

Use Linux amd64, Bash, Python 3, Git, curl, `flock` and coreutils. Catalog installation and updates need no Docker or project. Runtime commands require Docker Engine access and Compose v2 and fetch missing images on use. Historic pins such as `0.3.0-rc.4` still pull both images during setup. Public distribution requires no GitHub CLI, token, registry login or Composer credentials.

For OpenCode or Codex use the [setup prompts](https://github.com/rocker-code/m2t/blob/main/README.md#getting-started). Inspect `command -v m2t` and `$HOME/.local/bin/m2t` first. Report an existing version without updating; ask before installing if absent. Only update on request and report both versions.

Install from the terminal:

```sh
curl -fsSL https://m2t.run/install.sh | sh
```

Update manually:

```sh
curl -fsSL https://m2t.run/update.sh | sh
```

Without `pipefail` an empty transfer can exit zero. Require successful exit, a fresh `m2t: install complete` or `m2t: update complete` and working `m2t --help`. Both paths must resolve to `skills/m2t-integration-tests/scripts/m2t` under `${XDG_DATA_HOME:-$HOME/.local/share}/m2t/active`. Match its `manifest.json` version and revision to the message and expected release. Stop for recovery on conflicts, broken links or unknown versions. If confirmation is missing, check availability and use the verified download. Start a new agent session. Magento setup and a first existing unit test are optional; obtain permission before creating project files.

For the experimental pin `--version 0.3.0-rc.4`, follow the [verified download](https://github.com/rocker-code/m2t/blob/main/docs/installation-global.md#verified-download-before-execution). Use trusted dependencies and disposable development/test environments. See [recovery](https://github.com/rocker-code/m2t/blob/main/docs/installation-global.md#failures-migration-and-recovery) before replacing links or reverting the active version.

## Configure the open project

Once an approved stable **0.4.4 or later** is available, global installation and update register `m2t-setup` alongside `m2t-integration-tests`. Open your Magento project in a fresh agent session and paste:

```text
Use the m2t-setup skill to configure m2t for this project.
```

Confirm unresolved choices and authorize image preparation and missing files. See [Agents](https://github.com/rocker-code/m2t/wiki/Agents) for the expected report or use [manual configuration](https://github.com/rocker-code/m2t/wiki/Configuration).

If the skill is missing, check `m2t --version` and the links under `${XDG_CONFIG_HOME:-$HOME/.config}/opencode/skills/` and `$HOME/.codex/skills/` against `active/skills/`. Start a fresh session. Pinning `0.4.3` restores only the execution skill. After interrupted rollback, check the active version and retry the verified pin or explicitly update to restore both. Preserve unrelated skills.

## Development checkout

```sh
git clone https://github.com/rocker-code/m2t.git ~/tools/m2t
export PATH="$HOME/tools/m2t/bin:$PATH"
m2t --help
```

`bin/m2t` links to the skill CLI. Runner source changes trigger a local build when needed. `M2T_RUNNER_IMAGE` overrides the default. Update a clean checkout with `git -C ~/tools/m2t pull --ff-only` after reviewing changes. To stop using this installation remove its PATH entry; preserve any local work before retiring the clone.

## Legacy standalone skill

With Git repository access, `npx skills add rocker-code/m2t --skill m2t-integration-tests` selected the project skill; `-g` selected user installation. The skill contains `scripts/m2t`, libraries and Compose definitions. Check where the agent installed it and add its scripts directory to PATH only after checking for conflicts. This channel historically used `ghcr.io/rocker-code/m2t-runner:main`; current publication does not refresh that tag. Check availability and compatibility before relying on it. `npx skills update` and `npx skills remove m2t-integration-tests` apply to that installation only. Remove only links you own. Never prune Docker resources or private state as part of changing CLI paths.

## Magento credentials

Configure [access keys](https://commercemarketplace.adobe.com/customer/accessKeys/) privately in the executor's `$HOME/.composer/auth.json`. Use dummy values only in examples:

```json
{"http-basic":{"repo.magento.com":{"username":"PUBLIC_KEY","password":"PRIVATE_KEY"}}}
```

Host Python 3 validates the file even on warm vendor paths. Only the isolated suite dependency builder receives it when needed. Environment overrides and project copies are unsuitable. `reset --scope vendor` refreshes dependencies without changing credential selection. `m2t git` separately exposes its configured Composer home to trusted hooks. Verify `m2t --help` and `m2t status` before [first use](https://github.com/rocker-code/m2t/wiki/First-use).
