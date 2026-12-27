# Tasks

## 1. Static translations and discovery

- [x] 1.1 Confirm the design preflight and inspect all four pinned PNG views before editing. Run `python3 -B -m unittest discover -s tests/site -p '*_test.py'` and confirm browser and font availability.
- [x] 1.2 Extend `scripts/site/render.py` and add 13 complete catalogs. Review each against English for meaning, safety instructions, technical literals, labels, feedback and metadata. In `tests/site/render_test.py`, prove missing and blank fixtures fail completeness before fallback while rendering still escapes and falls back safely (T1).
- [x] 1.3 Generate document and link directions, native names, static links and discovery metadata. Run `python3 scripts/site/render.py` and extend T1 to compare all catalogs, pages, current links, canonical and reciprocal alternatives, sitemap and checked-in bytes against the approved locale set.
- [x] 1.4 Add the site unittest command to `runner-image.yml` alongside the existing Python steps in `test`. Verify it passes locally against checked-in outputs and the PR job propagates failures without rewriting files or changing permissions (T5).

## 2. Header and writing directions

- [x] 2.1 Update the shared header, icons, `site/style.css` and `site/app.js` for independent navigation and language disclosure. Regenerate and test the two named controls, option order and current state in static HTML; check both controls with mobile navigation closed (T1, T2).
- [x] 2.2 Adapt layout and mixed-script content for RTL. Regenerate and rerun T1, retaining prompt, README, command and escaping assertions. In Arabic and Hebrew verify LTR literals, exact clipboard text and localized success and denial. Check Japanese or Hindi glyphs and layout (T4).

## 3. Browser integration and visual evidence

- [x] 3.1 Serve this checkout's `site/` locally. At 1440 × 900 and 390 × 844 in English and Arabic, check GitHub, menu independence, expansion, focus, Escape, outside click, scrolling to Hindi, selection and reopening by keyboard and touch. Check narrow widths, breakpoint overflow, FAQ, steps and reduced motion (T2).
- [x] 3.2 Verify ordered browser preferences including `ru-RU`, Japanese at `#configuration`, saved choice on return, direct `/es/`, unsupported preferences, blocked storage returning to English and a static switch with JavaScript disabled (T3).
- [x] 3.3 Capture Brazilian Portuguese desktop and mobile closed/open plus RTL screenshots outside the checkout. Compare with the approved PNG, correct material differences and record remaining differences or verification limits for the PR (T2).

## Workflow follow-up

- Reconfirm local site and browser evidence on the final clean candidate. Include the pinned reference, screenshots, differences, limits and results in the PR; verify the hosted `test` job on that SHA (T5).
