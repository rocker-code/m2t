# Tasks

## 1. Protect and package the entry points

- [x] 1.1 P2: Guard the entire invocation in `scripts/render-bootstrap.py`, regenerate both scripts and update the verified download examples in `docs/installation-global.md`. Extend `bootstrap_test.py` to run both modes under sh/dash with isolated transfers: 404, empty, cuts in the heredoc, at the bare function name, through the arguments and marker and one byte short. Assert zero dispatch and unchanged destinations; verify complete runs, checked-file failures, status, cleanup and exact version handling.
- [x] 1.2 P1: Stage the generated pair in `.github/workflows/pages.yml` and update README preview/publication guidance. Lint the workflow, rehearse its package step locally and compare both root files byte-for-byte with generation. Verify stale output fails, the site and licenses remain intact and only `main` deploys.

## 2. Separate installation, update and optional project work

- [x] 2.1 P3: Align README, `docs/README.quickstart.md`, `docs/wiki/Instalacao.md`, stale Wiki entry links and authentication advice (including `Home.md`), and `skills/m2t-integration-tests/SKILL.md`. Check four independent README blocks, permissions, version and PATH diagnosis, fresh completion, help, prerequisites, recovery link, pending notice and optional configuration/test guidance in bootstrap, agent guidance and installed-package tests.
- [x] 2.2 P4: Update `scripts/site/` templates, catalogs and renderer, `site/app.js` and styling as needed. Regenerate the three pages. Verify ordering, localized copy targets and feedback, exact commands and URLs, optional steps, warning and existing tasks in `tests/site/render_test.py` and rendered HTML without JavaScript.
- [x] 2.3 P4: Compare `#start` with the base layout and #93 sketch at 1440×900 and 390×844. Exercise keyboard and touch, copy success and denial for all four targets in each locale; check exact clipboard or selected text, accessible labels, visible focus and overflow. Capture browser evidence and report any unavailable checks.

## 3. Verify public results without relying on pipe status

- [x] 3.1 P1/P5: Add direct script comparison to `scripts/smoke-public.py`, usable independently of Docker and releases. Test both anonymous GETs and reject non-200, redirects, HTML, switched modes and changed bytes before execution. Document how to compare against the deployed revision.
- [x] 3.2 P5: Run the advertised pipes with the distinct checked pin between install and update, then repeat update. Check independent stable expectation, fresh action output, active identity, image availability, CLI help and skill links. Extend `distribution_test.py` for success, stale or missing completion including empty repeat, invalid package and failed pull with prior state preserved. Assert sanitized evidence and actionable errors.
- [x] 3.3 P5: Update the anonymous runbook and evidence fields in `docs/installation-global.md`. Walk through isolation, expected versions, effective URLs, failure reporting and separate fresh-agent sessions with the installed HOME/XDG still available. Confirm simulations and link checks leave live results pending.
- [x] 3.4 P1–P5: After focused samples, run the distribution shell syntax and ShellCheck checks and both `tests/installer` and `tests/site` suites with `*_test.py` discovery. Reconcile the evidence matrix and preserve existing repository checks.

## Workflow follow-up

- L1: After Pages deploys, record direct anonymous HTTPS 200 and generated-byte equality for both URLs against the deployed SHA. This can run before releases exist.
- L2: Once two approved versions and both anonymous images are available, record clean Linux amd64 install, pin, update and repeat results. Record actual OpenCode and Codex discovery and public CLI use after install and update, including installed-state prompt behavior. Keep missing results pending and retain the public warning until real installation and update succeed.
