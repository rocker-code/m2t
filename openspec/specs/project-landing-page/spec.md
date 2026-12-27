# project-landing-page Specification

## Purpose

Help developers understand isolated Magento testing with M2T and give their agents reusable instructions for setup and daily tasks.

## Requirements

### Requirement: English project walkthrough
The site SHALL follow the approved English design from [#88](https://github.com/rocker-code/m2t/issues/88), from navigation and hero through the problem, AI agents, isolation, workflow, features, prompts, setup, configuration, FAQ, community and footer.

#### Scenario: Getting started
- **WHEN** a visitor follows the hero setup link
- **THEN** the setup prompt points to the current README and the page discloses pending public installation validation while that remains the documented status
- **AND** the configuration section shows a valid version 1 `.m2t/config.json` example with Magento root, unit, integration and synthetic GraphQL dump paths
- **AND** documentation, repository and releases links lead to the corresponding `rocker-code/m2t` resources

### Requirement: Accessible responsive interaction
The site SHALL retain the desktop and mobile compositions in all 16 languages without clipping or horizontal scrolling, provide visible keyboard focus and respect reduced motion. The [approved header](https://github.com/rocker-code/m2t/blob/cb7f3a9c57813d2047ff42fb80ef156871c04409/docs/design/issue-111/M2T-header.png) SHALL supersede the earlier header in every locale.

#### Scenario: Navigate the walkthrough
- **WHEN** a visitor uses the keyboard at 1440 × 900 or 390 × 844
- **THEN** they can follow section links, select the localized Prepare, Run, Iterate and Dispose steps with matching descriptions and illustrations, and expand and collapse FAQ answers
- **AND** mobile navigation opens and closes above stacked content
- **AND** with reduced motion enabled, scrolling and step changes avoid animation

#### Scenario: Reach both controls independently
- **WHEN** a visitor views either writing direction, including with mobile navigation closed
- **THEN** the physical right edge shows only an accessible GitHub icon linking to `https://github.com/rocker-code/m2t` followed by a globe, with no visible text, arrow or disclosure marker
- **AND** the logo stays on the left, preceded on mobile by the navigation toggle; desktop section links remain between the logo and icons
- **AND** the globe exposes its expanded state and a localized accessible name including the current language

#### Scenario: Select a language from navigation
- **WHEN** the visitor activates the globe by click, tap or keyboard
- **THEN** it turns orange and opens a dark panel below it aligned to the group's right edge, independently of section navigation
- **AND** all 16 native names appear in the order below without flags, each with its own language and direction; only the current page has a checkmark, orange text, tinted row and accessible current-page state
- **AND** the panel fits the viewport, keeps Português (Brasil) on one line at normal mobile widths and scrolls vertically to हिन्दी by touch or keyboard with visible focus
- **AND** switching from `#commands` takes the visitor to `#commands` in the selected language

#### Scenario: Dismiss the list
- **WHEN** the list is open
- **THEN** activating the globe again or clicking outside closes it, and Escape closes it and restores focus to the globe

### Requirement: Copyable agent prompts
Visitors SHALL be able to choose each task by keyboard and copy only the displayed localized task prompt, setup prompt or terminal command, excluding labels, instructions and expected outcomes. Translations SHALL retain safety instructions and technical literals. Copy actions, accessible names and feedback SHALL use the page language and identify the intended destination.

#### Scenario: Review Git changes
- **WHEN** a visitor chooses Git workflow and successfully copies the prompt in Brazilian Portuguese
- **THEN** the page confirms copying in Portuguese and the clipboard contains exactly the displayed request to inspect `m2t git status`, `m2t git diff` and `m2t git diff --cached`, suggest files and a commit message, and preserve files and staging
- **AND** Features separately describes the Git workflow capabilities

#### Scenario: Clipboard unavailable or denied
- **WHEN** copying a prompt or command fails or clipboard access is unavailable
- **THEN** the page selects only that item and explains manual copying in the current language without announcing success

#### Scenario: Review translated instructions
- **WHEN** readers compare setup and the nine tasks across languages
- **THEN** setup offers the recommended install prompt and separate update prompt first, both pointing to `https://github.com/rocker-code/m2t/blob/main/README.md`
- **AND** installation checks first, asks before installing if absent and reports an existing version without updating; explicit update targets the latest approved stable and reports before/after versions or the blocker
- **AND** configuration and one existing unit test are optional follow-ups
- **AND** the relevant tasks still protect code and staging, require isolated or synthetic data as applicable, keep the API on loopback, forbid reset or removal during status inspection, withhold secrets and raw logs, and require approval before cleanup

#### Scenario: Prefer the terminal
- **WHEN** a visitor reads the alternatives in English, Brazilian Portuguese or Spanish
- **THEN** each action copies exactly `curl -fsSL https://m2t.run/install.sh | sh` or `curl -fsSL https://m2t.run/update.sh | sh` as one line
- **AND** setup summarizes prerequisites, retains the pending warning until proven and links to `docs/installation-global.md` for version selection, recovery and download verification before execution

### Requirement: Project site publication
Only pushes to `main` SHALL publish the dedicated static site, its required assets and licenses and the two generated shell scripts to GitHub Pages. The README SHALL document local preview at the server root and publication at `https://m2t.run/`.

#### Scenario: Visit the deployed project
- **WHEN** a visitor opens `/`, `/pt-br/` or `/es/` on the official domain after deployment or follows the local preview instructions
- **THEN** CSS, JavaScript, images, icons and fonts load without a `/m2t/` prefix and the visitor can reach the configuration example via its section link

#### Scenario: Retrieve the generated scripts
- **WHEN** an anonymous client sends HTTPS GET requests for `/install.sh` and `/update.sh` on `m2t.run` after deployment
- **THEN** each returns 200 directly with the exact bytes generated for its mode at the deployed revision, independent of language preferences, without HTML or redirects

#### Scenario: Review before merge
- **WHEN** a pull request or a push outside `main` is processed
- **THEN** the Pages workflow performs no deployment

### Requirement: Localized walkthrough
The site SHALL serve the complete walkthrough as static HTML for the following languages, preserving section order, anchors, product names, commands, flags, paths, identifiers, external URLs and JSON example.

#### Scenario: Follow a static language link
- **WHEN** a visitor follows any of these links without JavaScript
- **THEN** the corresponding localized page opens directly

| Native name | Language | Path |
| --- | --- | --- |
| English | en | `/` |
| Português (Brasil) | pt-BR | `/pt-br/` |
| Español | es | `/es/` |
| Deutsch | de | `/de/` |
| Français | fr | `/fr/` |
| Italiano | it | `/it/` |
| Nederlands | nl | `/nl/` |
| Polski | pl | `/pl/` |
| Українська | uk | `/uk/` |
| עברית | he | `/he/` |
| 日本語 | ja | `/ja/` |
| 한국어 | ko | `/ko/` |
| 简体中文 | zh-Hans | `/zh-hans/` |
| العربية | ar | `/ar/` |
| Русский | ru | `/ru/` |
| हिन्दी | hi | `/hi/` |

#### Scenario: Read the site without scripts
- **WHEN** a reader requests any of the 16 pages without running JavaScript
- **THEN** the HTML contains the corresponding navigation, all sections through the footer, FAQ, alternative text, accessible names, buttons and copy feedback including errors in that language
- **AND** the four workflow steps, both setup prompts, both terminal commands, nine task prompts and expected outcomes are present in that language
- **AND** the setup guidance, installation status, configuration example and project links match the English walkthrough

#### Scenario: Read and copy mixed scripts
- **WHEN** a visitor reads Arabic or Hebrew
- **THEN** reading order and layout are RTL while code, commands and URLs remain LTR; all other pages use LTR
- **AND** copying a command yields the exact English-page command with localized success or manual-copy guidance

#### Scenario: Missing translation
- **WHEN** a localized text is missing or blank
- **THEN** the corresponding English text appears in its place without exposing an internal key or empty label

#### Scenario: Reject incomplete site updates
- **WHEN** a pull request has a missing or blank translation before fallback, inconsistent locale coverage or stale generated files
- **THEN** the site checks fail even if English fallback would hide the omission

### Requirement: Language selection
The site SHALL honor direct localized paths. At the root it SHALL prefer a valid saved manual choice, then the first supported browser language in preference order, then English. Only an explicit selector action SHALL change the saved preference.

#### Scenario: Resolve a first visit
- **WHEN** a visitor opens `/` without a valid saved choice
- **THEN** the first supported primary language selects its listed path, including regional variants such as `pt-PT` → `/pt-br/`, `ru-RU` → `/ru/` and `zh-CN` → `/zh-hans/`
- **AND** an unsupported list leaves the visitor at `/` in English and no detection result is saved

#### Scenario: Retain a section and manual choice
- **WHEN** a Russian browser opens `/#configuration` and the visitor chooses Japanese on the resulting Russian page
- **THEN** `/ja/#configuration` opens, a later root visit selects Japanese and `/es/` still opens Spanish without changing that choice

#### Scenario: Return to English and follow a shared link
- **WHEN** a visitor with a Brazilian Portuguese browser selects English and reloads the root
- **THEN** the page stays in English
- **AND** opening `/es/#faq` shows the Spanish FAQ and opening `/pt-br/` shows Portuguese, without replacing the saved English choice

#### Scenario: Switch with storage blocked
- **WHEN** reading or saving preferences fails and the visitor chooses another language, including English on a Portuguese browser
- **THEN** the requested page opens at the same section without bouncing back or entering a redirect loop

### Requirement: Localized page discovery
Each page SHALL include its own canonical HTTPS URL, localized title, description and sharing metadata, and reciprocal language alternatives in the initial HTML. The sitemap SHALL list each of the 16 canonical pages once.

#### Scenario: Inspect discovery information
- **WHEN** a client reads all 16 HTML responses and `/sitemap.xml` without executing scripts
- **THEN** each document's `lang` and canonical match its listed language and path under `https://m2t.run`
- **AND** each page includes the complete `hreflang` set including itself and `x-default` → `https://m2t.run/`
- **AND** sharing titles and descriptions match the page language, sharing URLs match the canonical and the sitemap contains exactly those 16 absolute URLs
