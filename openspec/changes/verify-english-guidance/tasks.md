# Tasks

## 1. Establish evidence before edits

- [x] 1.1 Re-scan all tracked paths including hidden directories, comments, examples, mixed and unaccented prose. Start the PR evidence list by path and time frame using every row of #98; apply design decision 1 throughout.
- [x] 1.2 Compare the current live Wiki inventory and content against `docs/wiki/`, reconcile newer or remote-only material including navigation, and collision-check #98's slug map and old published addresses.
- [x] 1.3 Check published artifacts, versions and channel warnings (baseline stable v0.2.2, experimental v0.3.0-rc.4) against installation, update, recovery and protected-tag workflows. Flag absent evidence and product discrepancies separately.

## 2. Correct, translate and align consumers

- [x] 2.1 Review every README, quickstart, global install and Git guide, policies and templates against scripts, hooks, credentials and workflows. Broaden AGENTS.md and set English defaults for project content and new GitHub issues.
- [x] 2.2 Translate all changelog history and remaining OpenSpec prose, attributing translated quotations and preserving historical paths, decisions and task states. Verify consumer-ci, execution-log-reader, global-distribution and project-landing-page specs; use the agent-test-guidance delta for E2E.
- [x] 2.3 Apply #98's per-page corrections and filenames for all 25 Wiki sources against CLI parsers, handlers, runner, workflows and tests. Cover scoped teardown, diagnosis, logs, sandbox ownership, availability and measurements. Verify GraphQL and CI in English. Index all pages from Home, update links, anchors and inventory, and preserve #32 history.
- [x] 2.4 Consolidate SKILL.md and batches.md with permission boundaries, bounded logs, explicit follow, manifest, resume, status and shell/JSON examples. Update installer assertions, heading boundaries and worktree extraction path; run matrix 5 and 6.
- [x] 2.5 Translate remaining project strings including CLI, benchmark inputs/report/assertions, runner summary, all three release helper messages and synthetic catalog label. Preserve `rancho-70`, encoding fixtures, interpolation and machine contracts. Compare budget and measurements; run matrix 3 and 7.
- [x] 2.6 Fix the site template Configuration link, verify every catalog and propagate factual fixes in each affected language. Regenerate via `scripts/site/render.py`; run matrix 4 including `/`, `/pt-br/`, `/es/`, accessible labels and language selection.

## 3. Prepare delivery evidence

- [x] 3.1 Check README recovery, repository and projected Wiki links and fragments locally (matrix 2). Prepare forwarding map and publication guide with separate revision and count fields for coordinator completion.
- [x] 3.2 Repeat scan and sample reviews (matrix 1 and 8). Supply PR evidence for corrected, translated, verified unchanged or blocked paths, remaining matches and reasons, tests and gaps.

## Workflow follow-up

- Coordinator: prepare the separate Wiki candidate after documentation is committed, complete the publication guide with real candidate evidence before the main PR, and repeat affected checks. Use a non-closing reference.
- After merge, complete design decisions 3–4 and live matrix 2. Record both final revisions and any permissions gap in the PR. Keep #98 open until verified.
