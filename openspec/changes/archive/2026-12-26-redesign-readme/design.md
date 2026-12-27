# Design

**[Open the README preview](#m2t)** · [Proposal](proposal.md)

<details>
<summary>Design decisions and review criteria</summary>

## Context

The [page](../../../../site/index.html) and its [setup prompt](../../../../site/app.js) form one path: a developer sends an agent here to install M2T, configure the project and run one existing unit test. See [Why](proposal.md#why).

## Goals / Non-Goals

**Goals:** Make that path easy to follow in a Markdown viewer. Keep a direct route to the commands and preserve the protections around downloaded scripts.

**Non-Goals:** Rebuilding the site's interactive controls, changing how M2T runs, or making public availability a prerequisite for reviewing the layout.

## Decisions

1. **Follow the body of the page.** Its navigation omits several topics. Keep the introduction plus ten sections in their original sequence. The opening links let readers jump to setup. Use the same checkout example through the problem, delegation and workflow. English is the editorial assumption for this preview; detailed guides retain their current language.
2. **Use static illustrations and real text.** The site crops artwork with CSS. The preview displays the complete images and keeps all instructions in text. Its white logo needs a dark background; keep the visible M2T heading and use the original logo only in dark mode. For the root README, use repository-relative links to tracked assets, with no dependency on the design bundle or a running website.
3. **Preserve the documented transfer.** Each shell block below is the existing [operator command](../../../../scripts/smoke-public.py) with line separators adjusted for a single physical line. Each must work on its own. A bare download pipeline could run partial input or hide a failed transfer. A shared setup function would require another copy step. The longer lines may scroll; offer the readable [full guide](../../../../docs/installation-global.md) alongside them.
4. **Check the actual copy targets.** `tests/installer/bootstrap_test.py` currently requires a byte-for-byte multiline match and Portuguese warning in all four guides. Keep those checks for the three detailed guides. Verify the two README blocks separately against the same command with only the reviewed separator changes. Exercise their exact text with the controlled transfer fixtures and both supported shells. Preserve the English warning, version guidance and the initialization and recovery coverage in `agent_guidance_test.py`.

## Risks / Trade-offs

- [Local-only artwork] → The design bundle is untracked here. Include only the approved logo and two illustrations in the eventual documentation change; check links from a clean checkout. Keep a text fallback for each image.
- [Unverified public channel] → Keep the notice immediately above both commands. Test with simulated responses only. The public distribution plan supersedes the older private download examples for this README.
- [Configuration drift] → Follow `project-initialization` and `project.py`: a fresh template gets a project-specific test key. Preserve the reviewed template across worktrees. The existing README's description of a public key is misleading.

## Migration Plan

Review the preview below, then update the root document, assets and documentation tests together during apply. Revert those scoped edits together if the rendered links or command checks fail. No service rollout is needed.

</details>

---

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="../../../../site/logo.svg">
    <img src="../../../../site/hero.png" width="170" alt="M2T">
  </picture>
</p>

# M2T

**Give your AI agent its own Magento environment.**

Keep debugging checkout while your agent runs Magento 2 tests in a separate Docker sandbox. Each Git worktree gets its own test data, so you can both work at the same time.

[Getting started](#getting-started) · [Task prompts](#task-prompts) · [Configuration](#project-configuration) · [Wiki](https://github.com/rocker-code/m2t/wiki/Home)

`Linux amd64` · `Docker` · `OpenCode` · `Codex` · [MIT](../../../../LICENSE)

## The problem

A customer can enter a postcode made entirely of spaces. You have the failing checkout open in your browser. To reproduce the bug, your agent needs to create a cart, change the shipping address and rerun the test. If you share a database, the agent can change the very cart you're inspecting.

## Built for AI agents

Give the agent a worktree and a task:

> Find out why checkout accepts a blank postcode. Add a regression test, show that it fails, then fix the validation and rerun the test. Tell me what changed and what you couldn't verify.

Your agent selects the tests. M2T prepares the environment and returns a short result. If a test fails, the agent can inspect the private log and bring the relevant evidence back to you.

## Isolation

![A developer's store and two agent sandboxes, each connected to a separate database](../../../../site/isolation.png)

| You · Local store | Agent A · Worktree A | Agent B · Worktree B |
| --- | --- | --- |
| Inspect the customer's cart | Test postcode validation | Test a new shipping rate |

Each integration sandbox has its own database and generated files. M2T can reuse compatible Composer dependencies across runs.

## How it works

1. **Prepare.** The agent locates Magento and checks which suites have the files they need.
2. **Run.** It runs the shipping address test in its worktree and confirms that the blank postcode slips through.
3. **Iterate.** It fixes the validator and reruns the affected tests, including a valid postcode.
4. **Dispose.** It reports the results and, with your approval, removes its integration instance. Compatible dependencies remain available.

## Features

| Task | What M2T provides |
| --- | --- |
| Run Magento tests | Existing PHPUnit suites for [unit and integration](https://github.com/rocker-code/m2t/wiki/Uso-diario) and [GraphQL](../../../../docs/wiki/GraphQL.md) |
| Test an external client | A local [E2E backend](https://github.com/rocker-code/m2t/wiki/E2E) with a verified API endpoint |
| Check PHP and Composer | [Containerized tools and hooks](../../../../docs/wiki/Ferramentas-PHP-e-hooks.md), including `m2t exec -- php -v` |
| Investigate failures | Private logs, JSON status, [run history](../../../../docs/wiki/Historico-de-execucoes.md) and [sandbox SQL](../../../../docs/wiki/SQL-no-sandbox.md) |
| Review changes | [Git commands](../../../../docs/git/README.md) in the selected worktree, with project hooks |

By default, `m2t exec` works on a disposable copy. `--write` lets a tool edit your checkout. `--git` grants access to Git metadata. Use both together only when the tool needs to change Git state.

## Task prompts

**Check a change**

> Use M2T to run the unit tests affected by my changes in this worktree. Report the test count, failures and anything you couldn't run. Leave the code unchanged.

**Investigate a failure**

> Review the last five M2T integration runs. Find the latest failure and explain whether it happened during setup or in a test. Summarize the evidence without pasting raw logs.

**Check GraphQL**

> Check whether this worktree has the synthetic data needed for GraphQL. If it does, test the cart operations I changed. Otherwise, tell me what's missing.

## Getting started

Open your Magento worktree in OpenCode or Codex. You can give your agent this prompt:

> Check whether M2T is installed. Follow this README to set it up and run one existing unit test. Ask before installing anything or creating project files. If a prerequisite is missing, stop and tell me what I need to do.

### Install or update

You'll need Linux amd64, access to Docker Engine with Compose v2, Bash, Python 3, Git, curl, `flock` and coreutils. [Check all requirements](../../../../docs/installation-global.md).

> **Public installer pending validation.** Anonymous installation and update have yet to be verified. If the download fails, stop and check the [recovery guide](../../../../docs/installation-global.md#falhas-migração-e-recuperação).

**Install**

```sh
(umask 077; d=$(mktemp -d) || exit 1; trap 'rm -rf "$d"' EXIT; trap 'exit 1' HUP INT TERM; code=$(curl -qfs --proto '=https' --max-time 60 --max-filesize 131072 -o "$d/script" -w '%{http_code}' https://m2t.run/install.sh) || { status=$?; echo 'm2t: download failed; check network and retry later' >&2; exit "$status"; }; [ "$code" = 200 ] && [ -s "$d/script" ] && [ "$(tail -n 1 "$d/script")" = '# m2t-install-complete' ] || { echo 'm2t: incomplete script; retry later' >&2; exit 1; }; sh "$d/script")
```

**Update**

```sh
(umask 077; d=$(mktemp -d) || exit 1; trap 'rm -rf "$d"' EXIT; trap 'exit 1' HUP INT TERM; code=$(curl -qfs --proto '=https' --max-time 60 --max-filesize 131072 -o "$d/script" -w '%{http_code}' https://m2t.run/update.sh) || { status=$?; echo 'm2t: download failed; check network and retry later' >&2; exit "$status"; }; [ "$code" = 200 ] && [ -s "$d/script" ] && [ "$(tail -n 1 "$d/script")" = '# m2t-update-complete' ] || { echo 'm2t: incomplete script; retry later' >&2; exit 1; }; sh "$d/script")
```

Both select the latest approved stable release. Updates are manual. See the [installation guide](../../../../docs/installation-global.md) for version pinning and prereleases such as `--version 1.3.0-rc.1`.

After installation, check `m2t --help`. If needed, add `$HOME/.local/bin` to `PATH` and start a fresh agent session to load the [M2T skill](../../../../skills/m2t-integration-tests/SKILL.md).

### Run your first unit test

1. In the target worktree, follow [Project configuration](#project-configuration) if the project is new or reports `project_not_initialized`.
2. For commands that prepare dependencies, configure `$HOME/.composer/auth.json` locally. Keep credentials out of the repository and chat.
3. Pick an existing unit test. Replace the example path below with its path relative to `magento_root`.

```sh
m2t unit app/code/Vendor/Module/Test/Unit/Model/PostcodeValidatorTest.php
```

Check the result and test count. The first run can take longer while M2T prepares dependencies. If preparation fails, use the reported stage and private log to diagnose the problem.

<details>
<summary>Try integration and GraphQL tests</summary>

Choose paths that exist in your project and check each suite's prerequisites first.

```sh
m2t test app/code/Vendor/Module/Test/Integration --filter Postcode
m2t graphql app/code/Vendor/Module/Test/ApiFunctional/GraphQl/AddToCartTest.php
```

For either suite, inspect a recorded run with `m2t runs show <id> --json`.

</details>

## Project configuration

With permission to create files in the worktree, run:

```sh
m2t init --json
```

Review `.m2t/config.json` and `.m2t/templates/env.php.template` before sharing them through version control. Check `capabilities.unit.missing` before your first unit test. A successful `init` checks file availability; you still need to run the test.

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

Check `error_code`, `guidance`, `created` and `preserved` before retrying. GraphQL needs a compatible synthetic dump and the reviewed template with its fixed test key. A missing dump leaves unit and integration tests available. [Configuration guide](../../../../docs/wiki/Configuracao.md)

</details>

## FAQ

**Do I need a running Magento store?**

No. M2T starts the services required for the selected test in Docker.

**Do I need PHP or Composer on my machine?**

Both run in containers. You can check PHP with `m2t exec -- php -v` before configuring a project.

**Can two agents work at once?**

Yes. Give each agent its own Git worktree and allow enough CPU and memory for both environments.

**How do I clean up?**

Check `m2t status` first. When you're ready to discard the current worktree's integration instance, use `m2t down`. See [daily use](../../../../docs/wiki/Uso-diario.md) for other scopes.

## Open source

M2T is [MIT licensed](../../../../LICENSE). If a test behaves differently in your project, [open an issue](https://github.com/rocker-code/m2t/issues) with the command, expected result and a sanitized summary.

[Development](../../../../docs/wiki/Desenvolvimento.md) · [Command reference](../../../../docs/wiki/Comandos.md) · [Troubleshooting](../../../../docs/wiki/Solucao-de-problemas.md)
