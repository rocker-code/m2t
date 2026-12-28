# Design

## Context

At `f7f2fa067845ec54751512c747dab88bb3201aef` (#115), Pages packages checked-in HTML for 16 locales on pushes to `main`. The live `repos/rocker-code/m2t/environments/github-pages/deployment-branch-policies` response permits only `type=branch, name=main`. The anonymous Latest response during planning was `v0.2.2` with no assets: the expected header has no version.

## Goals / Non-Goals

**Goals:** Keep one release decision per deployment and one source of validation for the site and bootstraps. Keep checked-in HTML reproducible.

**Non-Goals:** Release creation, approval or promotion, installer behavior changes, installation certification, version history, browser polling or a new service.

## Decisions

1. **Share selection up to the package transfer.** `scripts/distribution.py:220–238` currently ends `resolve` with `fetch(package)`. Extract the preceding selection into a helper returning the validated pair, package coordinates and source paths. Keep `resolve` as the installer wrapper with its original transfer, result, errors and explicit selector support. Regenerate `scripts/install.sh` and `scripts/update.sh` because `scripts/render-bootstrap.py` embeds the verifier. This avoids duplicating approval rules or intercepting downloads.
2. **Render at packaging time.** Give `scripts/site/render.py` an explicit Pages mode. Call the shared helper once with the default selector, using existing anonymous, bounded HTTPS requests for Latest, tag ancestry and `m2t-release.json`. Validate both assets' metadata; only the approval bytes are fetched. Derive the tag from the approved version and the link from the fixed GitHub release origin. Ignore supplied presentation URLs. Limit error handling to lookup and validation: on failure render every page afresh without the link. Keep template, filesystem and bootstrap failures fatal. Default `pages()` and local generation remain offline and versionless.
3. **Preserve the [approved header](https://github.com/rocker-code/m2t/blob/cb7f3a9c57813d2047ff42fb80ef156871c04409/docs/design/issue-111/M2T-header.png).** Add the small [#96](https://github.com/rocker-code/m2t/issues/96) link immediately after the logo, outside navigation. Escape the localized label, substitute one `{version}` and isolate the visible tag LTR. Reuse Geist, contrast and focus styles. Preserve `#menu + nav`, mobile toggle order, GitHub and globe positions, and `site/app.js` language behavior. Omit the entire link when unavailable.
4. **Refresh from `main`.** Add an hourly schedule away from the top of the hour to `pages.yml`, retaining main pushes, main-only execution, concurrency, permissions and bootstrap checks before upload. [Release events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows) use the tagged revision and ref, which can be old and cannot deploy here. [GITHUB_TOKEN](https://docs.github.com/en/actions/concepts/security/github_token) can also suppress downstream runs. A schedule handles later Latest designation and recovery independently of release tooling.

## Risks / Trade-offs

- Hourly rebuilds cost Actions runs and freshness depends on successful deployment → document eventual updates. Delayed or dropped schedules and failed deploys can leave the previous site online. GitHub can disable schedules after 60 days of public repository inactivity; re-enable them if needed.
- A shared resolver change affects both generated scripts → keep package verification and activation on the installer path and prove selection parity with existing fixtures. The version alone never clears the pending installation warning.

## Preflight and evidence

At Apply, compare `AGENTS.md`, `CONTRIBUTING.md`, `ACCESSIBILITY.md`, `openspec/config.yaml` and both workflows with the base above. Recheck installed `develop/references/{AI_WORKFLOW,WORKTREES,TEST_STRATEGY,VISUAL_ARTIFACTS}.md` (unversioned installation). Confirm discovery, Python, curl, Git, GnuPG, sh/dash and Chrome. No site or installer dependency lock, Magento sandbox or database is involved. Use this checkout, isolated temporary output and HOME, synthetic API/Docker fixtures and a loopback preview. Run focused samples before both full suites.

| #96 | Boundary and risk | Candidate proof (pending) |
| --- | --- | --- |
| T1 | Shared default selection → static header | Extend `tests/installer/distribution_test.py` with `PublicRelease` request logs: same stable identity, approval fetched, tarball only for installer. Extend `tests/site/render_test.py` for identical tags, canonical destinations, escaped labels and unchanged warning in all 16 locales. |
| T2 | Pages refresh without a source change | Exercise the Pages render entry twice with different stubbed approved Latest responses on one revision. Assert one selection per build, updated output and workflow wiring for main pushes and schedule through bootstrap checks and upload. |
| T3 | Ineligible Latest | Reuse `SelectionTest` and exercise omission for draft, prerelease, invalid tag, missing/duplicate assets and conflicting approval. Include an assetless legacy response. |
| T4 | Failure after success and recovery | Render into the same temporary output with success → missing/timeout/malformed response → success. Check no stale link, error sentinel or private data, working navigation, restored link and offline byte parity. |
| T5 | Responsive and accessible header | Check `/`, `/pt-br/`, `/es/` at 1440 × 900 and 390 × 844 with and without a fixture version. Verify names, keyboard activation and destination, logo, contrast, focus, menu and language switching. Sample RTL, zoom and overflow near 940px. Coordinate Chrome before/after evidence or report limitations. |
