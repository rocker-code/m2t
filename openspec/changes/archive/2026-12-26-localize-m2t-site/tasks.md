# Tasks

## 1. Static pages and preview

- [x] 1.1 Extract one layout from `site/index.html` and the English strings from it and `site/app.js`. Add the local renderer and catalogs outside `site/`. Add focused standard-library tests under `tests/site/` for escaped output, English fallback on missing/blank text and reproducible checked-in pages.
- [x] 1.2 Translate the full walkthrough, accessibility text, four steps, setup, nine tasks, outcomes and feedback. Generate all three pages. Check catalog completeness, compare commands, names, URLs, paths and parsed configuration against the base, and review each translated prompt for the safety constraints in the spec (I4, I5).
- [x] 1.3 Generate localized metadata and `site/sitemap.xml`. Extend static tests to inspect the initial HTML, language tags, sharing fields, exact self-canonicals, reciprocal alternates including `x-default`, sitemap URLs, IDs and fragment targets (I5).
- [x] 1.4 Replace the README preview symlink instructions with regeneration guidance and a root preview serving only `site/` on loopback. Follow the instructions, request all three paths and the sitemap without JS, and verify resources including inline icons and CSS fonts/images resolve without 404. Check licenses and the unchanged main-only Pages upload. Run the README checks in `tests/installer/agent_guidance_test.py` and `tests/installer/bootstrap_test.py` (I5).

## 2. Language selection and interaction

- [x] 2.1 Add the shared navigation selector and root negotiation in the template, `site/app.js` and `site/style.css`. In fresh browser contexts exercise `pt-BR`, `es-MX`, unsupported-only and ordered lists including English first. Check destination, fragment and absence of automatic preference writes (I1).
- [x] 2.2 Save manual choices defensively. With a Portuguese browser, select English, reload `/`, open `/es/#faq` and `/pt-br/`, then return to `/`. Check direct languages, FAQ destination and unchanged saved English. Also verify a saved non-English choice wins at `/` (I2).
- [x] 2.3 Handle storage failure and mobile menu dismissal. Block reads/writes and exercise a failed write with a prior preference. Switch from `#commands` by desktop keyboard and mobile touch, including back to English. Verify the selected language, visible focus, section, clean path and absence of redirect loops (I3).
- [x] 2.4 Bind shared step, task and copy controls to rendered content. By keyboard select Git in Portuguese, verify the three commands, exact clipboard equality and localized success. Check setup separately. Deny clipboard access in Spanish and verify only the request is selected with manual guidance and no success announcement (I4).

## 3. Integrated walkthrough

- [x] 3.1 Regenerate and check for drift. Compare the localized site at 1440 × 900 and 390 × 844 with the pinned frames and #91 sketch, including the open menu and long labels. Check for clipping and overflow, current option, focus, Escape, section links, four matching diagrams and descriptions, FAQ toggles and reduced motion. Correct material differences and retain comparisons for the PR or record `NOT VERIFIED VISUALLY` and the limitation (I3, I5).

## Workflow follow-up

- After verification, archive, spec sync and changelog, repeat the local static tests, README checks, preview and browser checks on clean final HEAD. Record evidence by I1–I5, the visual comparison or limitation, and required checks including `runner-image` on the PR revision.
- After the merged revision deploys, the coordinator repeats I5 on `https://m2t.run/`, `/pt-br/`, `/es/` and `/sitemap.xml`, including asset responses and configuration navigation. Keep the public result pending until observed.
