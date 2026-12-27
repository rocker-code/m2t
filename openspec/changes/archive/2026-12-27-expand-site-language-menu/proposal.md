# Proposal

## Why

Visitors to m2t.run have three language choices, hidden inside navigation on mobile. [Issue #111](https://github.com/rocker-code/m2t/issues/111) makes the selector directly accessible and brings the complete walkthrough to 13 more languages.

## What Changes

- Keep GitHub and a globe visible at the right of every header, following the [approved desktop and mobile views](https://github.com/rocker-code/m2t/blob/cb7f3a9c57813d2047ff42fb80ef156871c04409/docs/design/issue-111/M2T-header.png).
- Publish 16 static translations including Simplified Chinese, with RTL layouts for Arabic and Hebrew. Preserve the three existing URLs, language preferences, section links and exact copyable commands.
- Extend discovery metadata, the sitemap and pull request checks to every locale.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `project-landing-page`: Expand the accessible header, localized walkthrough, language selection and page discovery contracts.

## Impact

Changes cover `scripts/site/`, `site/`, `tests/site/render_test.py` and the `test` job in `.github/workflows/runner-image.yml`. No service, runtime dependency, CLI, README, Wiki, external documentation, deployment or unrelated redesign changes. [#98](https://github.com/rocker-code/m2t/issues/98) remains separate: its English documentation work must preserve all 16 website translations and their test data.
