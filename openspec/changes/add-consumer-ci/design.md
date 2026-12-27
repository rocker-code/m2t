# Design

## Context

`tests/installer/bootstrap_test.py` and `tests/cli/unit.bats` cover pieces of the flow. Neither proves a consumer job. The latest release observed during planning, `v0.2.2`, lists no assets. README still marks public installation pending.

## Goals / Non-Goals

**Goals:** Exercise the installed CLI from a trusted Magento checkout. Keep workflow, documentation and generated pages independently testable offline.

**Non-Goals:** Publishing releases, changing producer pipelines, certifying every suite or extending the CLI. Require a reproduced CI impediment before considering a targeted fix.

## Decisions

1. Keep `examples/github-actions/m2t.yml` outside active workflows. Use only pushes to a reviewed protected branch, `contents: read`, checkout without persisted credentials and a disposable Linux amd64 runner. Document trust in project code and dependencies. Avoid privileged PR triggers.
2. Follow the verified download in `docs/installation-global.md` with exact `--version`, fresh completion, active path/manifest identity and CLI help checks. Export the bin directory via `GITHUB_PATH`. Until a usable approved release exists, use an explicit required substitution that fails closed. Replace with a proven literal before acceptance. Floating latest and source builds could hide broken distribution.
3. Create a private job HOME under runner temporary storage before installation; persist its path across steps. Pass the secret only via setup-step environment, write with restrictive permissions (directory 0700, file 0600), disable tracing and keep it out of argv and subsequent environments. Never interpolate JSON into shell source. Require auth even on warm runs. Use M2T's private logs and bounded summaries; upload nothing.
4. Run `m2t unit` directly, retaining its status. Always remove owned temporary files, including after partial preparation. Guard removal by ownership and path; preserve primary failures and surface cleanup errors. Rely on unit scratch cleanup and disposable runner teardown for residual Docker state. Avoid global pruning. Document targeted teardown for persistent suite variants.
5. Link to tracked guide and YAML paths from generated pages so Wiki publication timing cannot break navigation. Extend the existing feature markup and locale catalogs; verify generation and keyboard use.

## Risks / Trade-offs

- Simulation misses hosted runner behavior. Require clean anonymous installation and both image pulls, plus real consumer runs. Keep the separate public install/update warning until its own distribution criteria pass.
- Hosted testing needs an authorized trusted project, dependencies and secret. If unavailable, retain pending tasks and record the exact missing input. Never substitute a local result.

## Evidence matrix

| #94 | Implementation | Proving check | Evidence |
| --- | --- | --- | --- |
| 1 | Exact setup, PATH, existing unit target | Offline step simulation; clean Actions run without dump, positive count and exit 0 | pending |
| 2 | Blocking command and cleanup | Simulated nonzero and cleanup error; hosted failing assertion and cleanup | pending |
| 3 | Private auth and trust boundary | Offline sentinel, missing/malformed JSON and foreign-file checks; cold missing-secret smoke | pending |
| 4 | Guide, index, README and localized links | `tests/site`, destination checks, desktop/mobile keyboard review | pending |
