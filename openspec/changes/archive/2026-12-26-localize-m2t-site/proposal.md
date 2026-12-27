# Proposal

## Why

The M2T walkthrough and its agent prompts are available only in English. [Issue #91](https://github.com/rocker-code/m2t/issues/91) gives Brazilian Portuguese and Spanish readers shareable pages with the same guidance and safety constraints.

## What Changes

- Serve complete static HTML in English at `/`, Brazilian Portuguese at `/pt-br/` and Spanish at `/es/` on `https://m2t.run`. Replace the former `/m2t/` publication and preview assumption.
- Let visitors switch languages from the desktop navigation or mobile menu without losing their section. Honor direct locale links, manual preferences and ordered browser preferences, including when storage fails.
- Localize the walkthrough, accessible text, setup and nine task prompts, outcomes and copy feedback. Preserve technical literals, safety instructions and the existing responsive interactions.
- Publish localized sharing metadata, self-canonicals, reciprocal language links and a three-URL sitemap. Document root-based preview in the README.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `project-landing-page`: extend the English walkthrough to three locales, specify selection and discovery, and update the publication contract for the official domain.

## Impact

Changes affect the static files in `site/`, local page generation and checks, and the README preview section. GitHub Pages keeps publishing `site/` on pushes to `main`. No backend, translation service, DNS, installer, CLI or external documentation changes.
