# Tasks

## 1. Trusted evidence

- [x] 1.1 Share the #122 read-only inventory, artifact and record checks with a Pages collector. Extend `tests/installer/matrix_test.py` to prove gate parity, authoritative producer selection, copied successes, cancellation, skip and rebuild invalidation (P1/P2).
- [x] 1.2 Select and recheck the current upstream push, use explicit candidate identity, bound reads and project safe observations. Exercise the full reader with synthetic Actions responses and real in-memory archives in `tests/site/`; verify a failed gate with valid peers, mismatched origin, changed attempt, truncation, expiry, zero execution, malformed runtime, unknown codes, seven-day boundary and recovery. Check no sensitive output (P1/P2/P6).
- [x] 1.3 Document status meanings, per-cell age, run selection and refresh limits in `docs/wiki/Magento-Matrix.md`. Compare against #122 v1, including assertion counts, unobserved errors and job-derived states (P2).

## 2. Shared publication

- [x] 2.1 Render the English README image, current-run destination and linked text alternative from one snapshot. Verify deterministic bytes, valid escaped XML, matching run/date/SHA and safe unavailable fallback, including hostile fields and restricted identifiers (P1/P4/P6).
- [x] 2.2 Extend `scripts/site/` templates, renderer, 16 catalogs and `site/style.css` beside the CI resources. Regenerate offline output. Extend `tests/site/render_test.py` for pre-fallback completeness, locale-specific dates, accessibility, RTL, missing states and exact observations. Compare mixed, nine-cell, added-suite and 21-cell fixtures across both surfaces, preserving release and navigation behavior (P1/P3/P4).
- [x] 2.3 Wire the existing Pages package job to the collector. Adapt `tests/site/pages_test.py`'s copied fixture, permissions and release-only request/byte expectations while retaining existing assertions for release fallback, template failures, bootstraps, trigger restrictions and deploy separation. Prove one collection per build, no token propagation, repository writes or recursive triggers; check failure then refresh and offline regeneration (P1/P2/P6).

## 3. Runtime guidance

- [x] 3.1 Integrate one short English path into README and a branch-switch walkthrough in `docs/wiki/Troubleshooting.md`. Cover permission, explicit update, profile and workflow links, isolation, cache counts, missing Docker, unsupported patch and interrupted pull. Preview Markdown, follow links and check examples against released and candidate CLI behavior, preserving historical evidence, installer caveats and prompts (P5).
- [x] 3.2 Rehearse the branch change and failed acquisition/retry with disposable fixtures and Docker stubs; reuse `tests/cli/init.bats`, installer distribution, compatibility, bootstrap and agent guidance cases. Check private output stays local, unrelated state survives and cache counts cannot imply a pass. Add focused coverage for any missing documented behavior (P5/P6).

## 4. Integrated checks

- [x] 4.1 Compare the pinned site and rendered candidate at 1440×900 and 390×844 in English, pt-BR and Arabic; check Hebrew direction, zoom, keyboard order, focus, header association, no overflow, runtime details and README readability. Capture comparisons for the PR or record `NOT VERIFIED VISUALLY` with the concrete limitation (P3).
- [x] 4.2 Run focused samples below before broader checks. Compare requests, elapsed time and output sizes for nine and 21 cells; inspect generated duplication, unchanged offline regeneration and publication contents. Run applicable local suites and record evidence, limitations and pending hosted checks in Validation (P1–P6).

## Validation

Planning baseline `542df07ad5a3c53a21c71570d8470b583c96c0f4`: recheck `AGENTS.md`, `CONTRIBUTING.md`, `ACCESSIBILITY.md`, `docs/wiki/Engineering-Principles.md`, base workflows and installed develop planning, test, CI and visual guidance on transfer. Before broad runs confirm discovery, tools, fixture isolation, cleanup ownership and actual checkout/mounts. Use hosted checkout modes for source hashes. Site checks use Python fixtures; installer tests require Git and GnuPG. Verify Docker isolation before Bats. No live store, personal credentials or new package installation required for rendering.

| ID | Implementation and risk | Focused proof | Evidence |
| --- | --- | --- | --- |
| P1 | Pages job, collector and both outputs; release and matrix refresh independently | `pages_test.py` plus mixed failed-gate fixture, source link parity and request count | Passed; release and matrix failure/recovery isolated |
| P2 | Shared gate reader and age policy; Pages has a different run identity | `matrix_test.py` Gate and collector fixtures for retries, stale, invalid, interrupted and recovered evidence | Passed; nine results also read from upstream run 52687211844 using archived base inputs and hosted modes |
| P3 | Feature section, catalogs and CSS; generated HTML and existing controls | `render_test.py`, `analytics_test.py`, desktop, mobile and RTL comparisons | Passed; Chrome 159 and Firefox 162, four languages, both sizes, keyboard, 200% CSS zoom, no overflow |
| P4 | Reviewed suite definitions and runtime projection | Compare exact lines, patches, versions, order and links at three, four and seven suites | Passed; extra suites synthetic only |
| P5 | README setup blocks and Wiki recovery; stable can predate catalog behavior | `agent_guidance_test.py`, `bootstrap_test.py`, `distribution_test.py`, `compatibility_test.py`, init fixtures and preview | Passed; checked v0.4.2 source, Markdown and links; isolated branch switch, interrupted download and recovery with stubs |
| P6 | Transport, public fields and rendered links | Inject synthetic secrets, markup and alternate URLs; inspect all published bytes and captured diagnostics | Passed; no private fields or token forwarded to Git, release lookup or static files |

Pre-archive local proof `evidence:ev-20261230T062416Z-1c639183` verified/passed before checklist updates: 28 site, 178 installer, 18 benchmark and 537 Bats cases. Policy and discovery rechecked against the planning baseline; only Pages packaging changed among workflows. Python 3.14.8, Git 2.55, GnuPG 2.4.9 and amd64 Docker 29.10.2; issue checkout mounted read-only at `/code`, dedicated image tags, disposable fixture homes and stubbed Docker. No live store or dependency installation in the project.

Single local samples including validation and rendering: nine and 21 cells used 16 and 28 matrix reads, 24.2 and 23.8 ms with in-memory responses, 817,794 and 866,094 generated bytes including all locales and sitemap. Live nine-cell collection took 13.08 s. Offline regeneration is byte-stable with one additional HTML line per locale. Hosted duplication, final candidate CI, deployment, image cache behavior and scheduled refresh require separate live observations.

## Workflow follow-up

- After verification, strict validation, archive, sync and changelog, verify required local suites on clean final HEAD, including site and installer discovery with `*_test.py`, and applicable `tests/run.sh` checks. Record evidence IDs outside the commit.
- Keep trusted hosted `test`, nine checks and `Magento compatibility` independent. Report actual Pages readback separately when available. No release, settings change or Wiki push.
