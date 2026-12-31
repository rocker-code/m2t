# Spec Delta

## MODIFIED Requirements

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

## ADDED Requirements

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
