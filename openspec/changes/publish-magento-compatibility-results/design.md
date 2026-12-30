# Design

## Context

At `542df07ad5a3c53a21c71570d8470b583c96c0f4`, `pages.yml` packages `site/` on main pushes and hourly. A push can precede the matrix jobs. `scripts/site/render.py` already separates offline generation from release lookup. `tests/live/matrix_gate.py` validates individual outcomes but returns status strings and expects the producer environment. Pages runs in a different workflow. [Run 52687211844](https://github.com/rocker-code/m2t/actions/runs/52687211844) is a reference for #122, never a fallback. The Latest tag at planning, `v0.4.2` (`f706134`), predates catalog installation and multi-version selection.

## Goals / Non-Goals

**Goals:** Let a reader trace each result to a specific candidate, see what was observed, and safely try the appropriate runtime. Keep reporting read-only, static, bounded and reproducible for a given snapshot.

**Non-Goals:** Changing the producer, gate verdict, release approval, CLI, workflow triggers, branch rules or repository settings; enabling future suites; adding a dashboard, filters, client-side requests or a second publishing service.

## Decisions

### 1. Read one current run during Pages packaging

Keep serialized push/hourly publication. Limit packaging to upstream `main`, `contents: read` and `actions: read`, with checkout credentials disabled. Expose the default token only for collection. Keep anonymous stable selection independent and deploy permissions confined to the existing environment job. A completion trigger would expand the publication boundary; the scheduled build already picks up completed results, retries and expiry.

Check the upstream main ref against the checkout SHA and select the latest `runner-image.yml` push on `main` without a success filter. Verify repository and head repository, workflow path, event, branch, SHA, positive run ID and attempt, and UTC date. Reject mismatches, PRs, manual runs, tags and forks, even in Actions. Recheck the selected identity after collection; discard a raced snapshot. Avoid deploying a superseded checkout. Never search older runs for usable cells.

Reuse `scripts/release_artifacts.py` transport protections, including removal of authorization on storage redirects. Bound API payloads, inventory size, requests and total collection time; timeouts degrade reporting without suppressing template failures. Fetch only the small catalog and result archives into memory. No image archives, execution of downloaded data, untrusted URLs or raw exception logging. Keep private input and temporary files outside `site/`.

### 2. Share #122 validation and project safe fields once

Use `tests/live/matrix_cell.py` rows and suite definitions. Factor only the necessary read-only paths of `matrix_gate.py` and `matrix_images.py` so Pages can supply an explicit verified push identity and receive checked records. Keep the gate's existing environment, catalog digest input, summaries and strict success criteria intact. Copying the validator risks inconsistent verdicts. Do not substitute the Pages run ID, attempt or event.

1. Use complete job inventories for attempts 1 through the latest and a complete artifact listing; reject truncation and ambiguous identities. Latest scheduled job wins. Preserve the original successful attempt for a copied success only when runner ID and start/end match and completion predates copy creation. A skipped, cancelled or genuinely repeated job supersedes earlier results.
2. Resolve the authoritative successful `test` build. Verify its unique `matrix-<run>-<build>-catalog` archive, derive the catalog digest from verified `catalog.json` bytes and validate against the candidate checkout, hosted modes (`umask 022` before checkout), source labels and pinned inputs. A producer rebuild invalidates earlier cells. Validate each `magento-v1-<run>-<attempt>-<line>-<suite>` archive the same way: origin, job window, name, expiry, size, digest, single expected member and unique JSON keys.
3. Enforce exact v1 keys, types, run URL, SHA, fixture, attempts, catalog, line, suite, time window, patch, profile, versions and applicable image identities. Require agreement with the authoritative job. Preserve running/cancelled from jobs even without an upload. Verified passes require 1/2, 3/3 and 1/39 cases/assertions respectively; preserve verified assertion failures and zero-count errors including unobserved nulls. A broken cell affects only that cell; unproved shared inputs suppress dependent results. The aggregate conclusion cannot supply a cell.
4. Project only state, validated observations and dates plus verified public run identity. Use one UTC clock per build. Reject future evidence; at age **≥ 7 × 24 hours** replace a verified pass with Stale, including carried results. This proposed weekly freshness window makes aging visible well before 90-day artifact expiry. Preserve failure and interruption information. Invalid or expired evidence takes precedence over age. Construct links from constants and checked identifiers. Exclude fixture revisions, image IDs, paths, tokens, logs and payload text.

### 3. Publish one snapshot in two forms

Generate one self-contained English SVG at a fixed `m2t.run` path for the README and the localized HTML from the same projection. Use escaped text, neutral styling, fixed layout rules and no scripts, external assets or embedded artifact markup. Include main SHA, date, run number, observed patches and all cell labels. A single image avoids mixing separately cached cells. Put descriptive alt text, a persistent text link to the equivalent table and a **current source run** link alongside it. Resolve the latter through a fixed Pages HTML file with an immediate redirect and visible fallback anchor to the constructed upstream run URL. Without trusted identity, show unavailable and the workflow link only. No Git writes, bot PRs or recursive runs.

Extend Features beside the CI resources in `scripts/site/index.html` at `#compatibility`. Reuse `site/style.css` typography, contrast, logical spacing and focus treatment. Use caption, scoped row/column headers, wrapping labels and compact runtime details keyed by suite and line. Keep technical literals isolated LTR in RTL text. Translate headings, suite labels, states, accessible names, UTC date patterns and scope notes through the existing 16 catalogs. Keep values separate from labels and escape for HTML/XML. Future reviewed suite definitions and translations extend both outputs; exercise seven rows with synthetic data only.

Keep ordinary offline `pages()` network-free with a compact localized unavailable entry. Generate full tables and README assets in the deployed build only, including unavailable cells on lookup failure. Reuse a single template and renderer, regenerate tracked outputs, and inspect added duplication against the 4.4% baseline, especially repeated HTML. Preserve catalog completeness, fallback, sitemap, bootstraps, analytics consent and version selection checks.

### 4. Keep guidance tied to the installed version

Extend the existing README first test flow and `docs/wiki/Troubleshooting.md`, linking `docs/wiki/Magento-Matrix.md`, `skills/m2t-integration-tests/compatibility.md` and the workflow. Check release-specific behavior before describing it as available. Keep 2.4.9 consumer CI, restore history and installed PHP 8.4 smoke distinct from candidate PHP 8.5 suite evidence. Cover the catalog CLI's install/update behavior, exact manifest and lock selection, missing-image acquisition, sandbox separation and permission before initialization. Show only safe `init --json` runtime fields: successful `reused` with zero `built` and `pulled` describes fully cached image preparation. Avoid inferring test or vendor success. Preserve other worktrees and generations; diagnose availability and retry the same selection after correcting inputs or Docker access.

## Risks / Trade-offs

- **Publication delay and image proxies** → Show a dated snapshot and run number, avoid green badges, explain refresh and cache lag, and offer direct text access to the current table and source. Static output cannot expire between successful deployments.
- **Reader drift or rate limits** → Use the existing bounded checks, one read per build across locales, safe unavailable output and scheduled recovery. Compare fixture request counts, elapsed time and output bytes for nine and 21 cells.
- **Rendering regressions** → Compare against the pinned checkout at desktop and mobile widths, including Arabic and Hebrew, keyboard focus and zoom. Protect the existing walkthrough and avoid changing shared layout defaults.

## Migration Plan

Ship the references, reports and workflow together through the reviewed change. Verify the first normal main build and subsequent scheduled refresh against their source run when available; report pending hosted observations separately. Roll back through a reviewed revert of the reporting changes. No state migration, workflow dispatch, release or live Wiki write is required.
