# Design

## Context

The repository has no web stack or site tests. Pages already uses workflows, with no deployment yet. The [approved export](https://github.com/rocker-code/m2t/tree/acac2ac64b902d3f23ff630bbb157a7edc4ffd70) pairs `M2T-rebuilt.fig` (M2T • Design) with `previews/1440.png`, `previews/390.png` and `reference/`.

## Goals / Non-Goals

Match the two frames with one static page. Keep installation guidance in `README.md`, configuration semantics in `docs/wiki/Configuracao.md` and Git behavior in `docs/git/README.md`. The page presents prompts; it never executes them.

## Decisions

- Use semantic HTML, responsive CSS and small local JavaScript in `site/`. A framework would add a build for a single page. Preserve the black canvas, orange accents, Geist typography, diagrams, desktop columns and mobile stacking. Treat the prototype as untrusted: inspect it as text only, review asset provenance and SVG content, and include the Geist and Lucide notices with used assets.
- Use section anchors, a disclosure menu, native FAQ disclosures and keyboard controls with visible focus and announced state. Keep the four steps and nine task choices in page-local data. Use the same prompt text for rendering, clipboard and manual selection; confirm only a successful write. Avoid a second, legacy copy attempt that could mask failure.
- Keep `.github/workflows/pages.yml` separate from `runner-image.yml` to isolate publishing privileges. Trigger only on pushes to `main`; use official actions to upload only `site/` with read-only checkout and deploy that artifact in a dependent `github-pages` job with `pages: write` and `id-token: write`. No build or design fetch in CI.

## Risks / Trade-offs

- Broken project paths or clipped code → use relative asset URLs, wrap long text and verify a local `/m2t/` mount in Chrome.
- Stale setup claims → recheck the README before shipping and retain the pending notice while anonymous installation remains unverified.
- Static checks cannot prove public availability → separate local evidence from the live P1 check.

## Migration Plan

The first merged push publishes the site. The coordinator checks the deployment and public URL after merge. For rollback, restore and redeploy the last good site through `main`; if the initial deployment must be withdrawn, the authorized maintainer can unpublish it.
