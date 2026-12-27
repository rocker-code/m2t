# Design

## Context

At [45743e0](https://github.com/rocker-code/m2t/tree/45743e0523ed29f676fdcec2390b465927a08313/site), `index.html` supplies English markup and `app.js` supplies the steps, prompts and feedback. `.github/workflows/pages.yml` uploads `site/` directly. The old spec and README preview mount it at `/m2t/`; [#91](https://github.com/rocker-code/m2t/issues/91) supersedes that path. The approved [desktop](https://github.com/rocker-code/m2t/blob/acac2ac64b902d3f23ff630bbb157a7edc4ffd70/previews/1440.png) and [mobile](https://github.com/rocker-code/m2t/blob/acac2ac64b902d3f23ff630bbb157a7edc4ffd70/previews/390.png) frames establish the visual baseline. Use the issue sketch for the new control and the shipped page for current content.

## Goals / Non-Goals

**Goals:** Keep a single editable layout, expose readable pages before scripts run and reuse the existing interactions, local assets and licenses. Keep local preview identical to the published directory structure.

**Non-Goals:** No runtime translation requests, web framework, Pages build step, changes to hosting or bootstrap scripts, prompt execution, or redesign of the walkthrough.

## Decisions

1. **Render locally and commit the output.** Use a small Python standard-library renderer with one HTML template and plain text catalogs outside `site/` (e.g. `scripts/site/`). Generate the three `index.html` files and `site/sitemap.xml` deterministically. Three hand-edited pages would duplicate hundreds of lines; translating in the browser would leave the original responses incomplete. Keep markup, anchors, shared literals and the JSON example in the template. Escape inserted text for its HTML context. Resolve each missing or blank value from English; fail generation if the source text is also absent. Check shipped catalogs for completeness separately so fallback cannot conceal incomplete translations.

2. **Use one locale table.** Associate `en`, `pt-BR`, `es` with `/`, `/pt-br/`, `/es/`. Generate selector links, `lang`, absolute self-canonicals, all four alternates and sitemap locations from these paths and `https://m2t.run`. Use localized title and description for Open Graph sharing, with the canonical URL and an existing absolute image URL. Keep resources local: use root paths in HTML including inline icon URLs, stylesheet-relative URLs in CSS and fragment-only section links. A global base URL would redirect fragment links away from their locale.

3. **Enhance the rendered content.** Render the steps and prompts as readable content, then use shared `site/app.js` to activate the existing tabs, task selection and copy controls. Use fixed step IDs (`prepare`, `run`, `iterate`, `dispose`): `site/style.css` selects sprite positions through `aria-labelledby`, currently derived from English labels. Localize step counters, panel titles, controls, help and status messages too. Use one plain text node per request for display, clipboard and failure selection. Keep the existing success-after-write and detached-panel protections. Review safety wording against the base prompts and the README setup guidance, including permission before installation or file creation.

4. **One selector inside navigation.** Use a native disclosure with ordinary language links, the current language in the summary and a marked current link. This permits explicit selection even of the displayed language on a direct visit. Place it after FAQ, before GitHub on desktop and inside the expanded mobile menu. Preserve Geist, dark colors, orange focus, responsive columns and mobile stacking. Adjust spacing or collapse navigation earlier if long labels require it. Narrow the document click handler in `site/app.js` so opening the selector keeps the mobile menu open; preserve dismissal, Escape and focus return.

5. **Resolve language only at `/`.** Direct localized routes always win. Read a supported manual choice from local storage defensively. Otherwise scan the ordered browser languages (single browser language if necessary), matching the complete primary subtag case-insensitively, stopping at the first match including English. Default to English. Use history replacement only for automatic navigation away from `/`; preserve the section fragment. Never save detection or direct visits. On explicit choice save just the supported locale if possible, then follow its fixed same-origin path with the current fragment.

   If storage cannot reliably persist English, carry a root-only `?lang=en` override for that navigation before detection, retaining the fragment. Consume it without writing a preference and restore the clean root URL through history replacement. Ignore unknown values. This avoids bouncing to the browser language or an older saved choice after a failed write. A later fresh root visit with storage blocked can detect again. No query parameter enters discovery metadata or supplies a redirect destination.

## Risks / Trade-offs

- Generated files can drift → compare regenerated output with committed files without modifying them. Test fallback separately using an omitted translation.
- Translation can change operational meaning → check technical literals and parse the JSON; compare all ten requests semantically, including prohibitions, approvals and data boundaries. Keep the installation warning while documented.
- Local success can mask hosting or layout failures → inspect each route without scripts, then exercise the selector, keyboard, touch and clipboard in a browser. Keep the public smoke separate from local evidence.

## Migration Plan

Preview by serving `site/` directly on loopback. The existing main-only workflow publishes the checked-in pages and licenses together. After deployment, verify the merged revision on `m2t.run`; if rollback is needed, restore the prior site and corresponding sources through `main`. No persisted data migration is required.
