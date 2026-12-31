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
Visitors SHALL be able to choose each task by keyboard and copy only the displayed localized task, installation or update prompt, canonical project setup sentence or terminal command, excluding labels, instructions and expected outcomes. Translations SHALL retain safety instructions and technical literals. Copy actions, accessible names and feedback SHALL use the page language and identify the intended destination.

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

#### Scenario: S11 Configure the open project
- **WHEN** a visitor activates the available project setup action by keyboard or pointer
- **THEN** the clipboard receives exactly `Use the m2t-setup skill to configure m2t for this project.` including the period, without markup, quotes, additional instructions or surrounding whitespace
- **AND** the page never executes it, reports success only after copying and keeps the install and update targets and installation measurement independent

### Requirement: Release-aware project setup guidance
All 16 static pages SHALL offer the same project setup sentence immediately after the installation instructions and before manual configuration only when the existing approved public Latest selection identifies an available stable release at least `0.4.4`. The site MUST preserve independent publication of both generated installer scripts and the existing installation status.

#### Scenario: S11 and S12 Eligible release
- **WHEN** an eligible release is selected on a main build or scheduled refresh
- **THEN** each page offers a localized heading, instruction to open the Magento project in a fresh agent session and paste the sentence, and an accessible copy action with localized success and manual-copy announcements
- **AND** the English action is “Copy prompt”; keyboard focus stays visible, text wraps on narrow screens, RTL layout preserves the English sentence left-to-right, and the exact sentence remains visible and selectable without scripting

#### Scenario: S11 Readers precede availability
- **WHEN** the site is built offline, Latest is older, unavailable, a draft, a prerelease, unapproved or missing valid assets, or lookup fails after a successful build
- **THEN** the resulting pages omit the entire project setup prompt and its controls without a stale fallback, keeping installation, update, manual setup and independent eligible version links intact
- **AND** the next successful refresh with an eligible stable release restores the prompt without another source change, package download or browser release lookup

### Requirement: Project site publication
Only pushes to `main` and hourly scheduled refreshes on `main` SHALL publish the dedicated static site, its required assets and licenses and the two generated shell scripts to GitHub Pages. The README SHALL document local preview at the server root and publication at `https://m2t.run/`.

#### Scenario: Visit the deployed project
- **WHEN** a visitor opens `/`, `/pt-br/` or `/es/` on the official domain after deployment or follows the local preview instructions
- **THEN** CSS, JavaScript, images, icons and fonts load without a `/m2t/` prefix and the visitor can reach the configuration example via its section link

#### Scenario: Retrieve the generated scripts
- **WHEN** an anonymous client sends HTTPS GET requests for `/install.sh` and `/update.sh` on `m2t.run` after deployment
- **THEN** each returns 200 directly with the exact bytes generated for its mode at the deployed revision, independent of language preferences, without HTML or redirects

#### Scenario: Review before merge
- **WHEN** a pull request or a push outside `main` is processed
- **THEN** the Pages workflow performs no deployment

#### Scenario: Latest changes without a commit
- **WHEN** a different approved stable release is published or designated Latest without changing `main`
- **THEN** the next scheduled build that successfully reads and publishes it updates all version links from `main` without manual edits, pushes or deployment from a tag

#### Scenario: Reproduce the site offline
- **WHEN** a contributor generates the checked-in site or runs the site tests without network access
- **THEN** generation reproducibly omits the version and tests require no live release data

### Requirement: Current stable release link
Each Pages build SHALL select at most one tag from the public `https://api.github.com/repos/rocker-code/m2t/releases/latest` using the default `global-distribution` release selection and approval checks. Selection for display SHALL use only public metadata and the verified approval record, without downloading the package, executing the installer or changing the installation status.

#### Scenario: Follow approved release notes
- **WHEN** Latest is a published stable release whose tag, revision, approval and distribution assets agree
- **THEN** all 16 static headers show the identical untranslated `v`-prefixed tag beside the logo as a separate link to `https://github.com/rocker-code/m2t/releases/tag/<tag>` with the exact validated tag
- **AND** the logo still links to `#top` and the installation warning remains independent of the version

#### Scenario: Navigate the localized header
- **WHEN** a visitor uses the keyboard on desktop or mobile with a version present
- **THEN** the link has readable contrast, visible focus and a localized accessible name containing the full tag, rendered left-to-right even in RTL layouts
- **AND** the English, Brazilian Portuguese and Spanish catalogs use “Current stable version: {version}”, “Versão estável atual: {version}” and “Versión estable actual: {version}” respectively
- **AND** the navigation toggle, section links, GitHub icon and language selector retain their positions and behavior without clipping or horizontal scrolling

#### Scenario: Latest cannot be trusted
- **WHEN** Latest is missing, unpublished, a draft, a prerelease, malformed, unapproved or incompatible, including missing or ambiguous assets
- **THEN** the build produces usable pages without a version link, fallback tag or empty focus target
- **AND** no other release, image alias or checkout revision supplies a substitute

#### Scenario: Lookup fails and later recovers
- **WHEN** a lookup fails, times out or returns invalid data after a successful selection
- **THEN** the resulting publication omits the previous version and exposes no credentials, internal metadata or raw errors
- **AND** the next successful scheduled publication with eligible data restores the link automatically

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

### Requirement: Localized consumer CI links
The features section SHALL provide a static CI resource block in all 16 supported locales. It SHALL link to the English guide and the single versioned YAML with translated visible copy, accessible link names and accurate validation status. Existing prompts, navigation and layout SHALL be preserved.

#### Scenario: Discover the workflow without scripts
- **WHEN** a reader opens any supported page with JavaScript disabled
- **THEN** both links use that page's language and open the same respective guide and YAML destinations as the README
- **AND** each translation is present before fallback

#### Scenario: Keyboard navigation in each locale
- **WHEN** readers tab to and activate the links on desktop or mobile
- **THEN** both links have visible keyboard focus and their labels wrap without clipping or horizontal scrolling
- **AND** Arabic and Hebrew preserve right-to-left layout and reading order with left-to-right technical literals

### Requirement: Optional, consent-based site measurement
Only a configured Pages build on the exact HTTPS production origin SHALL offer localized GA4 analytics. Collection SHALL require explicit consent and be independent of locale preference. The site SHALL remain usable without analytics. The CLI, installation scripts and developer environments SHALL remain outside the measurement boundary.

#### Scenario: Choose or withdraw consent
- **WHEN** a visitor has not made a choice, rejects analytics or cannot persist a choice
- **THEN** the site makes no Google tag or analytics requests and buffers no interactions
- **WHEN** a visitor accepts through the localized prompt or footer preferences
- **THEN** the current page initializes the M2T stream once and preserves the choice across localized routes
- **WHEN** a visitor withdraws consent
- **THEN** measurement stops and the site's GA4 cookies are cleared

#### Scenario: Measure installation interest
- **WHEN** a consenting visitor copies the agent installation prompt successfully
- **THEN** the site reports one installation prompt copy without sending clipboard contents
- **AND** failed copies, task examples, terminal commands and updates do not count
- **AND** repository, documentation and explicit language changes are measured separately from page loads and scroll depth

#### Scenario: Disable tracking
- **WHEN** the stream ID is missing or unexpected, or a local preview is rendered
- **THEN** neither a consent prompt nor the analytics script reference appears in generated pages

### Requirement: Automatic main compatibility snapshot
Each main Pages publication SHALL use read-only evidence from at most one trusted upstream `runner-image.yml` push to `main` for the current revision. It SHALL refresh the English README summary and all localized reports together, independently of stable release availability, without writing to Git or starting compatibility runs.

#### Scenario: P1 Trace the tested revision
- **WHEN** a main push or hourly refresh finds the latest matching run, even with a failed aggregate check
- **THEN** both surfaces show the same main SHA, UTC run date, outcomes and source run destination
- **AND** readers can distinguish representative native checks from declared profile coverage and published release validation

#### Scenario: P2 No trusted snapshot
- **WHEN** the current run is absent, untrusted, ambiguous, changes attempt during collection or cannot be read
- **THEN** reporting shows unavailable without reusing a previous success, inventing a run link or blocking independent site content
- **AND** a later successful refresh recovers automatically; ordinary offline generation stays deterministic and makes no live claims

### Requirement: Attributable compatibility cells
Reports SHALL use the reviewed matrix lines and enabled suites in stable order, applying the `magento-matrix` evidence contract independently to each cell. Only a verified successful job with the expected positive case and assertion counts and matching observed runtime can show Passed. Each refresh MUST replace successes at least seven days old with Stale.

#### Scenario: P1 and P4 Extend the reviewed matrix
- **WHEN** Unit, Integration and GraphQL are enabled and later reviewed additions expand the matrix to seven suites
- **THEN** both reports grow from nine to 21 cells across 2.4.7, 2.4.8 and 2.4.9 without accepting rows from arbitrary input
- **AND** readers see exact observed patches (initially 2.4.7-p10, 2.4.8-p5 and 2.4.9) and can inspect verified profile, PHP, Composer, PHPUnit and applicable service versions by selection on the site

#### Scenario: P2 Reconcile incomplete and retried checks
- **WHEN** a job is retried or evidence is incomplete
- **THEN** the latest scheduled execution governs, preserving untouched verified successes only within the same run, revision, fixture and producer build under the documented copied-job rules
- **AND** a newer skip, cancellation or rebuild prevents fallback; missing, expired, malformed, conflicting, unknown or unproved results show Unavailable for affected cells
- **AND** verified assertion failures show Failed, verified preparation or execution errors show Error, and active and cancelled jobs show Running and Cancelled respectively

#### Scenario: P2 Age of a carried success
- **WHEN** the verified cell timestamp reaches seven days before the refresh, even if a peer was just retried
- **THEN** that success loses its passing indication and the public guidance explains the freshness boundary

#### Scenario: P6 Unsafe evidence
- **WHEN** data contains injected markup, a foreign link, restricted identifiers, credentials or private diagnostics
- **THEN** the publication exposes only validated public summary fields and constructed upstream links, with no arbitrary artifact content in pages, images, links or build diagnostics

### Requirement: Accessible localized compatibility results
The site SHALL present a static semantic table in every supported locale with a caption, associated suite and version headers, text states, localized dates, fallback messages and accessible link names. The README SHALL offer a concise English summary, an accessible text link to the equivalent table and a path to the source run.

#### Scenario: P3 Read and navigate the report
- **WHEN** readers visit any of the 16 locales without scripts, on desktop or a narrow screen, or navigate by keyboard at increased zoom
- **THEN** results and links remain readable with visible focus, preserved header associations and no clipping or page overflow
- **AND** Arabic and Hebrew retain RTL flow with isolated LTR identifiers; unknown states use the localized unavailable label
- **AND** navigation, release presentation, agent prompts and consumer CI guidance remain usable

### Requirement: Runtime selection and recovery guidance
The README SHALL provide a short English quick start with version-independent agent prompts, links to the workflow and profile policy, and scope limits. Reviewed Wiki sources SHALL explain branch changes, unavailable Docker, unsupported bases, interrupted downloads and safe retry using commands appropriate to the installed version. Guidance MUST distinguish profile coverage from exact fixture results.

#### Scenario: P5 Switch branches and recover a pull
- **WHEN** a reader follows the example after a branch change or failed pull
- **THEN** they can distinguish global installation and explicit updates from on-demand image preparation, identify verified image reuse without sharing paths and check isolated suite inputs before retrying
- **AND** guidance preserves incompatible or unowned state, separates cache reuse from test success and keeps historical 2.4.9 results distinct from current main evidence

#### Scenario: V10 Interpret an adjacent patch
- **WHEN** a reader compares `2.4.8-p4` with a published result for `2.4.8-p5`
- **THEN** guidance explains that a release with base matching selects `m248` for both and still checks the project's exact version and runtime
- **AND** the result applies only to the exercised patch and selection; recovery explains how to check the installed policy and supported base without changing a project pin to match a fixture
