# Tasks

## 1. Guide setup in the selected project

- [x] 1.1 Add `skills/m2t-setup/SKILL.md` and align the execution skill and Wiki `Agents.md`. Extend `tests/installer/agent_guidance_test.py` for exact and natural discovery, single-command limits, CLI identity, install permission, explicit update and separation from routine execution (S1, S4, S7).
- [x] 1.2 Cover safe root and suite choices, authorization for writes and image preparation, selectors and repeat behavior in the skill and Wiki `Configuration.md`. Check against `tests/cli/{worktree,init}.bats`, including the existing JSON example, ambiguous applications, custom XML and invalid or preserved settings (S5–S7).
- [x] 1.3 Add bounded result and recovery guidance to the skill and Wiki `Troubleshooting.md`. Verify exit/JSON agreement, partial writes, metadata versus discovery errors, independent diagnostics, per-suite gaps and redaction using guidance checks, `compatibility_test.py` and `tests/cli/{init,doctor,status}.bats`; add missing focused cases (S4, S7–S10).

## 2. Verify and activate the selected release

- [x] 2.1 Extend `scripts/{package_release,distribution}.py` for the exact tagged setup file and release-specific inventories. Extend `package_test.py` and `distribution_test.py` for regular-file modes, independent original catalog fixtures, earlier pins and rejection of crossed, incomplete or unsafe archives before dispatch, even with updated checksums (S1–S3).
- [x] 2.2 Register both skills through `active` in `scripts/install.py`. Preserve validation of the previous installation and reconcile managed links on historical rollback through the bootstrap. Exercise fresh default/custom XDG install, single-skill upgrade, repeat, subsequent refresh, explicit rollback and re-upgrade. Check CLI help/version, identity, installed contents and link targets in both agents (S1, S2).
- [x] 2.3 Extend installer failure tests for both setup destinations, foreign entries, damaged active inventory, partial link creation, interrupted activation and rollback, and concurrent updates. Demonstrate safe retry and preservation of prior resources, unrelated skills, worktrees and caches (S3).
- [x] 2.4 Regenerate `scripts/install.sh` and `scripts/update.sh` with `scripts/render-bootstrap.py` for each bootstrap change. Verify both scripts with `bootstrap_test.py`, `sh`/`dash` syntax and shell lint. Update `scripts/smoke-public.py` and its simulated tests to check release-specific registrations, correct failure detection, fresh completion, independent acquisition and sanitized evidence (S1–S3).
- [x] 2.5 Align `README.md`, `docs/installation-global.md` and Wiki `Installation.md` on the two skills, version boundary, paths, session refresh, missing skill and rollback recovery. Preserve the installation prompts and public validation warning. Check links, command examples and installation guidance tests (S1–S3, S12).

## 3. Offer the approved prompt on eligible pages

- [x] 3.1 Render the single canonical sentence after installation using the existing approved Latest lookup and setup controls. Extend `tests/site/{pages,render}_test.py` for offline and `0.4.3` omission, `0.4.4` and later stable inclusion, failed validation, loss and recovery, unchanged header logic and independently staged scripts (S11).
- [x] 3.2 Localize surrounding text and accessible feedback in every catalog. Verify eligible HTML order, exact selectable text, LTR isolation, copy targets, hidden controls without scripting and independent analytics across locales. Run offline regeneration and check checked-in outputs. Document how to preview the eligible state without publishing it (S11).
- [x] 3.3 Put the identical sentence in the reviewed Wiki journey with the availability condition, fresh-session instructions and manual alternative. Test prompt equality, example integrity and guide navigation against the rendered candidate (S12).

## 4. Verify the integrated candidate before archive

- [x] 4.1 Run the [design matrix](design.md#verification-and-pre-flight) focused checks, then the affected full installer, site and CLI/runner suites after pre-flight. Record candidate identity, actual selections, proof references, failures and remaining assumptions. Compare package and skill bytes, download counts and first/repeated image work. Check no new service, dependency or credential access (S1–S12, P01–P12).
- [x] 4.2 Smoke a verified local package outside this checkout in isolated disposable homes after fresh install and upgrade. Use the eligible rendered prompt and guide with a synthetic `src/` project at `2.4.8-p4`. Verify actual public CLI initialization, diagnostics, file/Git comparisons, repeat and negative walkthroughs against S4–S10. Attempt fresh agent discovery and invocation on each path where possible without user credentials; record actual sessions or precise gaps separately from simulations and CLI evidence (S1, S2, S4–S10, S12).
- [x] 4.3 Review the candidate against all three deltas and the redacted S1–S12 results. Confirm strict change validation, record outstanding external checks explicitly and resolve implementation or required local proof gaps before archive.

## Workflow follow-up

- Use native verification and archive, inspect synchronized specs and update the changelog. Verify required local suites again on the final clean commit and retain exact-commit evidence, independent review and required hosted checks.
- For the PR, the coordinator supplies S11 browser interaction results and genuine desktop/mobile before/after screenshots for the approved placement, including pt-BR and RTL, or states the visual limitation. Separate simulated eligible pages from live availability.
- After merge, the coordinator verifies deployed reader bytes and prior-release continuity before the separate `0.4.4` release. Verify the eligible Pages refresh, published Wiki journey, anonymous install/pin/update/repeat and real fresh OpenCode and Codex sessions after install and upgrade separately (S1, S2, S4, S9, S11, S12). Keep unavailable evidence pending.
