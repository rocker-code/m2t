# Design

## Context

At `0e4ed7693f151f36acb44e2fc02fc1ec43439d74`, #254 has landed and the published Latest is still `0.4.3`. Its exact-version policy can reject `2.4.8-p4` after finding `src/`. `project.py` sets `magento_root` before version resolution and fills `runtime` only after resolution. A failure may leave initial capability values, verified image progress or completed writes. See [proposal](proposal.md) for the user journey.

`scripts/distribution.py` currently expects one full catalog inventory for both the first catalog and new packages. `scripts/install.py` registers one skill per agent. `scripts/site/render.py` already obtains a single approved stable tag at deployment; checked-in pages intentionally omit live release data.

## Goals / Non-Goals

**Goals:** Carry a single approved prompt through one verified package and a permission-aware setup in the intended worktree. Make an existing selection, an unanswered question and a blocked prerequisite distinguishable before retrying.

**Non-Goals:** No new CLI command, output schema, compatibility policy, runtime copy, agent configuration service, automatic update, default test execution, analytics event or site redesign. Keep the original execution skill and existing manual workflows. No release, deployment or Wiki publication as part of the change.

## Decisions

### 1. Keep discovery and reporting in a short skill

Use `skills/m2t-setup/SKILL.md` with matching directory, name, explicit setup description and existing attribution conventions. A dedicated description lets agents find setup without loading routine execution instructions. Keep the execution skill's authorized `project_not_initialized` recovery and point first-time setup questions to the new skill. An explicit single-command request takes precedence over either workflow.

Follow the README installation checks, including PATH versus managed executable and active release identity. Stop on conflicting provenance before trusting a command. Use only the installed public CLI; for an older version explain missing evidence and recovery. Avoid a bundled launcher, separate version resolver or PHP preflight that might fetch an image before approval.

For first setup inspect only safe local markers and filenames as data. Honor the nearest `.m2t/config.json` up to the Git boundary, including invalid or sparse settings. Outside Git stay at the selected directory. Skip private, generated, linked and nested checkout paths. Verify candidate roots using regular `composer.json`, `bin/magento` and `app/bootstrap.php` markers. Leave final discovery and validation to the CLI. Ask before choosing among roots, then inspect `dev/tests/{unit,integration,api-functional}` under the chosen application. Recognize `phpunit.xml.dist` for unit/integration and `phpunit_graphql.xml.dist` for GraphQL; surface plausible custom `.xml` and `.xml.dist` choices, requesting explicit intent for uncertain GraphQL input. Pass reviewed names as literal, quoted suite-relative arguments. A missing stock input is a possible suite gap. Never create a substitute.

Explain writes and Docker image acquisition before `init`. Respect settled permissions; stop when required input or authorization is missing. Reconcile the original status with one v1 `action: init` result, success/exit code, root, optional runtime, project file evidence, configured selections and per-suite findings. Require coherent evidence before claiming success. Preserve specific failure codes and guidance, and distinguish unknown findings from empty `missing` lists on early failure. Retain completed writes across interruption. Report read-only `doctor` and `status` separately, including unavailable checks. Keep only safe, relative facts in the user's language. Never paste raw command streams or open credentials, templates or dumps for the report.

### 2. Select the inventory using the approved version and full revision

Extend the tagged-tree scan in `scripts/package_release.py` to cover the entire setup directory. Require exactly one additional `0644` regular blob. Keep the existing runtime prefix, size bounds, archive format, generated catalog, approvals and asset count. Choose the expected set in `scripts/distribution.py` before dispatch:

| Approved identity | Required inventory | Installer behavior |
| --- | --- | --- |
| Existing exact `PREVIOUS_RELEASES` pairs (`0.3.0-rc.4`, `0.4.2`) | Original pre-catalog files, execution skill only | Original eager checks and pulls |
| `FIRST_CATALOG` = `0.4.3` at `bbb322105900cb0480b5aab035828d6e147677a6` | Entire original catalog inventory including verifier, policy 1/1 and schema 2 catalog with matrix revision 1; no setup | Original Docker-free activation |
| New packages | Both skills, full policy 2/2 and schema 2 catalog with matrix revision 2 | Docker-free activation |

Derive the two historical inventories before extending current modes. Keep exact name, type, mode, digest, manifest, recipe and catalog checks. Inferring history from absent files or an archive's schema would admit incomplete packages. Regenerate both standalone scripts. The installed `image_catalog.py` checks its own release's `PACKAGE_MODES`; preserving the original package bytes is essential to `--version` and subsequent runtime selection.

### 3. Keep one activation point and handle older installers explicitly

Extend the existing locked link set with the adjacent `m2t-setup` directory at each supported destination, through the same `active` pointer. Keep absolute XDG handling, prior manifest and installed-byte validation, staged help, immutable reuse, conflict checks and rollback of newly created links. Check the expected skill inventory for the previous packaged identity independently of the candidate; retain the older Git-blob installation check. Do not silently repair a damaged installation or accept a reduced inventory as a historical release.

The unmodified historical installers switch `active` and only manage the execution skill. They cannot retire the two setup links. For a successful single-skill pin, reconcile just those managed links in the current bootstrap after original installer dispatch. Reacquire the same installation lock, recheck the exact active target and selected identity, and act only on exact managed symlinks through that pointer in the selected configuration. Preserve foreign entries and any concurrent newer activation. Never delete a directory or edit a published installer. If reconciliation is interrupted or cannot safely finish, report the actual state, keep the usable CLI and document retry of the verified pin or upgrade. A failed pre-switch pin must leave working setup links intact. Directly linking to a version directory would leave an old skill active across upgrades.

Use the same identity distinction in `scripts/smoke-public.py`: check each expected link and its own `SKILL.md`, record four paths for current releases and two for historical pins, and keep the acquisition checks distinct. Installed paths alone cannot prove an agent selected the expected skill.

### 4. Render one conditional panel

Use the approved placement in [#255](https://github.com/rocker-code/m2t/issues/255) and [existing installation section](https://github.com/rocker-code/m2t/blob/0e4ed7693f151f36acb44e2fc02fc1ec43439d74/site/index.html#L686-L760). The issue supplies text and placement with an illustrative layout; there is no separate design export. Insert the panel in `scripts/site/index.html` under `#start #prompt` after `$commands`, before `#configuration`. Reuse `setup.html`, `site/app.js` `enableCopy`, status feedback and `site/style.css` patterns. Keep the message a single English LTR text node, with language and direction on the element, outside translated copy. Localize surrounding text, accessible names and feedback via all 16 catalogs. Keep it selectable with script disabled; omit the install analytics marker.

Use `render.py`'s existing `stable_tag()` result from `dist.select_release(None)` and compare the validated stable numeric triple with `(0, 4, 4)`. String comparison would misorder `0.4.10`. Omit the complete panel for missing or ineligible results, including offline rendering. A valid older tag still gets its header link. No new request, client-side visibility toggle, workflow change or fallback to `main`. Refresh offline outputs through the renderer and check for drift. Explain the release condition in the installation and preview guidance.

## Risks / Trade-offs

- **P01/P05/P08:** One instruction file and two directory links add bounded storage. Compare package and skill bytes, request counts and cold/repeated setup image counts. Use concise summaries and bounded choices. Avoid extra Docker work, external dependencies or per-locale lookups.
- **P02/P06/P09/P10:** Configuration and image preparation have separate effects. Test refusals before either, isolate HOME/XDG and project fixtures, and compare file bytes, modes and Git state on repeat and failure. The pointer switch is atomic; retiring links on an old pin is a recoverable follow-up. Do not infer permission to clean other configuration roots.
- **P03/P04/P07/P11/P12:** Static text and simulated releases give deterministic coverage. They cannot establish fresh-session behavior or public delivery. Keep versions, revisions, selection, action results, verified file changes and unverified environments distinct. Use synthetic data and redact evidence.

## Verification and pre-flight

Use `AGENTS.md`, `docs/wiki/Engineering-Principles.md`, `CONTRIBUTING.md`, `openspec/config.yaml` and `.github/workflows/{runner-image,pages}.yml` at the base above. Reconcile them at Apply with the installed `develop` skill and its `AI_WORKFLOW`, `TEST_STRATEGY`, `WORKTREES`, `REVIEW_POLICY` and `VISUAL_ARTIFACTS` references. Check fixture ownership, physical tools and versions, discovery, disposable paths, the selected checkout mounted read-only at `/code` by `tests/run.sh`, and any shared image tags before broad runs. No application dependency installation is required; fixture locks are test inputs. Preserve existing CI discovery and security checks.

All results below are **planned**. Run representative focused checks first. Record each result with the tested candidate, evidence reference, environment and remaining limits in Validation.

| ID | Boundary and current assumption | Proving check |
| --- | --- | --- |
| S1 | `package_release.py`, `install.py`, `smoke-public.py`; one skill per agent today | Extend `tests/installer/{package,distribution,bootstrap}_test.py`: tagged bytes and modes, isolated default/custom XDG, both generated scripts, installed help/version, four correct links, constant requests, no Docker. Check discovery separately. |
| S2 | `distribution_test.py` builds `0.4.3` from current resources; `image_catalog.py` expects its own verifier | Freeze the old inventory independently of the new producer. Exercise default and exact `0.4.3`, upgrade, repeat, next release, rollback and re-upgrade. Assert original policy, links, CLI, retained version bytes, caches and peer worktrees. Keep earlier eager pin and legacy migration cases. |
| S3 | Archive selection, previous manifest, link creation and pointer switch | Extend the existing rejection, tamper, interruption, concurrent update and simulated public smoke cases. Cross inventories with refreshed checksums, omit or link setup, collide at each new destination, interrupt pin/update and retry. Require no dispatch on invalid input, unchanged foreign files, working CLI and correct links. |
| S4 | `agent_guidance_test.py` checks prose; installed workflow needs separate proof | Feed the rendered sentence to an isolated candidate workflow on disposable `src/`. Compare the selected skill, permission, actual CLI calls and exits, files and diagnostic findings with the report. Check natural request routing and explicit command limits. |
| S5 | `project.py` handles discovery; agent must ask first | Reuse `tests/cli/{worktree,init}.bats` and exercise `.`, nested and competing roots. Record the pause, no effects before the decision, then the reviewed relative selector. |
| S6 | `init.bats` covers stock/custom integration and repeat | Add guidance checks and walk through competing suite names, uncertain GraphQL input, explicit integration choice and repeat. Compare selectors, stored paths and unchanged bytes and permissions. |
| S7 | `worktree.bats` and `init.bats` cover invalid config, template recovery and interrupted writes | Add a denied-permission walkthrough, dirty/staged sentinels, missing or shadowed CLI and untrusted input. Check no unauthorized commands, writes, image preparation or sensitive output. |
| S8 | `compatibility_test.py` and `init.bats` cover metadata and policy errors | Exercise missing root, ambiguous/invalid metadata, conflicting pins and unsupported base separately. Check recovery, retained exit and unknown runtime even with successful diagnostics; include inconsistent result evidence. |
| S9 | #254 `init.bats` product fixture | Reuse the exact `2.4.8-p4` lock under `src/` in candidate smoke. Expect inferred root, exact patch, `m248`, no Composer change and safe warm retry. Contrast with the original `0.4.3` policy rejection. |
| S10 | `init.bats`, `doctor.bats`, `status.bats` distinguish static gaps and environment observations | Omit only the dump, then simulate unavailable Docker or diagnostics. Check independent suite findings, no false verdict, no startup, import or secret in the summary. |
| S11 | `tests/site/{render,pages,analytics}_test.py` assume four setup controls offline, one Latest fetch and one install marker | Preserve offline assertions; check omitted/old, invalid, prerelease, `0.4.4`, `0.4.10`, failure and recovery. Inspect all locales before fallback and eligible HTML. Exercise actual keyboard copying, denial, no script, focus, wrapping and neighboring controls in English, pt-BR and RTL at desktop and narrow sizes. |
| S12 | `agent_guidance_test.py` expects four README installation blocks; `worktree.bats` extracts the Wiki JSON example | Preserve those fixtures. Check guide links, prompt equality and manual fallback; walk through candidate pages and Wiki sources from a clean project, then verify published guidance separately. |

## Migration Plan

1. **Before archive:** Exercise a verified local candidate outside the source checkout with temporary HOME/XDG, isolated agent state, synthetic project and controlled release/image fixtures. Include a fresh install and an upgrade from one skill. Attempt fresh discovery and invocation for each available agent where isolation permits without personal credentials. Record exact limitations; separate CLI walkthroughs, simulated endpoints, discovery and real invocations. Never present a simulated transcript as an agent run.
2. **PR evidence:** Compare base and eligible candidate in a browser at 1440 × 900 and 390 × 844, including pt-BR and RTL. The coordinator captures before/after views and records interaction results or explicit visual limitations. Preserve a separate offline/older-release view. Keep private screenshots and logs out of tracked sources.
3. **After merge, separately:** Confirm main Pages serves both regenerated readers before the `0.4.4` release. Check script bytes and the existing stable path, withhold the prompt until eligible. After publication verify approved Latest, the next main Pages refresh, Wiki and the anonymous install → exact `0.4.3` → update → repeat smoke on a disposable host. Confirm both skills and the prompt in fresh OpenCode and Codex sessions after install and upgrade. Retain pending warnings until the existing evidence contract is satisfied.
4. **Recovery:** If selection regresses, the next build omits the prompt. Keep compatible readers deployed while new archives are selectable. Use a verified exact historical pin for explicit local rollback and a verified update to restore both skills. Never replace release assets, move tags or alter project inputs to recover.
