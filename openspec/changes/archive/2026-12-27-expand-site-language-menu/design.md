# Design

## Context

At `fc125f2d5485e592ae782db2ffb0b250419fff26`, `scripts/site/render.py` reads three 201-key catalogs. `site/app.js` already derives preferences from rendered links. `pages.yml` publishes checked-in `site/` on main; PRs run `runner-image.yml` without site checks.

## Goals / Non-Goals

**Goals:** Keep static navigation, translated content, discovery and preference matching consistent across writing directions. **Non-goals:** Client-side translation, new storage formats, CI infrastructure or changes to publication. Keep the existing configuration link until #98 updates the shared template and regenerates every locale.

## Decisions

1. Use one ordered locale definition in the renderer for tags, paths, names and directions. Derive links, page attributes, alternates and sitemap together. Keep English as the escaped fallback and validate raw catalogs separately. An independent expected list in the tests catches a locale omitted everywhere.
2. Move `#language` beside `.git` outside `#navigation` in `scripts/site/index.html`. Native `details`/`summary` exposes disclosure state and works without scripts. Keep real links and the existing `m2t.language`, primary-tag matching, hash forwarding and one-use `?lang=en` override. Reconcile focus and dismissal with the separate mobile toggle.
3. Keep the physical header positions fixed while navigation and body follow the document direction. Set each option's own `lang` and `dir`. Use logical spacing for RTL content and isolate technical runs, including URLs in prompts, with markup or styles that preserve escaping and `.message` text. Directional characters inserted into commands would leak into the clipboard.
4. Reuse Geist, system fallback fonts, icon masks, `--accent` and focus styles. Match the spacing and six-row preview in the four inspected views at `cb7f3a9`, allowing shorter viewports to scroll. Dim content behind the open mobile panel; exclude the presentation canvas, captions and hero crop. Scope FAQ rotation to avoid rotating the globe.

## Risks / Trade-offs

- Nonempty text can still lose meaning → review each translation against English, especially prompt safeguards, split configuration sentences, placeholders and technical literals.
- Longer labels and mixed scripts can overflow → check the 940px navigation breakpoint, mobile panel bounds, keyboard scrolling, fallback glyphs and exact clipboard text.

## Preflight and evidence

At the base, seven site tests passed on Python 3.14.8. Chrome 159 and fallback fonts are available. Recheck `AGENTS.md`, `openspec/config.yaml`, the workflows and installed develop policies at Apply. Use this checkout's standard-library tests and serve its `site/` at the root on a free loopback port with isolated browser profiles. No site lockfile, external fixtures, shared database or Magento sandbox. The README lists the original routes and supplies English prompt fixtures; preserve both.

| #111 acceptance (in order) | Implementation | Proof pending on candidate |
| --- | --- | --- |
| T1 · 2, 5, 6 | Catalogs, renderer, templates, generated files | Extend `tests/site/render_test.py`: raw key parity, negative fixtures, escaping/fallback, static content, menu links, metadata, sitemap and byte freshness. Review translations separately. |
| T2 · 1, 7 | Header, `site/style.css`, `site/app.js` | Browser: desktop/mobile English and Arabic, keyboard and touch through Hindi. Compare Portuguese closed/open views with the pinned PNG and show RTL. |
| T3 · 4 | Generated anchors and preference handlers | Browser: ordered detection, saved choice, deep links, fragments, blocked storage and script-free navigation. |
| T4 · 2, 3 | Direction, prompt and setup panels | Browser: Arabic, Hebrew and Japanese or Hindi; verify glyphs, mixed text, exact copy and denied clipboard feedback. |
| T5 · 6 | `runner-image.yml` → `test` | Run T1 before any regeneration in PR CI. Verify the hosted job for the candidate SHA separately from local evidence. |
