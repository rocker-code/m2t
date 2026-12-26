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
The site SHALL retain the desktop and mobile compositions without clipping or horizontal scrolling, provide visible keyboard focus and respect reduced motion.

#### Scenario: Navigate the walkthrough
- **WHEN** a visitor uses the keyboard at 1440 × 900 or 390 × 844
- **THEN** they can follow section links, select Prepare, Run, Iterate and Dispose with matching descriptions and illustrations, and expand and collapse FAQ answers
- **AND** mobile navigation opens and closes above stacked content
- **AND** with reduced motion enabled, scrolling and step changes avoid animation

### Requirement: Copyable agent prompts
Visitors SHALL be able to choose each task by keyboard and copy only the displayed task or setup prompt, excluding labels, instructions and expected outcomes.

#### Scenario: Review Git changes
- **WHEN** a visitor chooses Git workflow and successfully copies the prompt
- **THEN** the page confirms copying and the clipboard contains exactly the displayed request to inspect `m2t git status`, `diff` and `diff --cached`, suggest files and a commit message, and preserve files and staging
- **AND** Features separately describes the Git workflow capabilities

#### Scenario: Clipboard unavailable or denied
- **WHEN** copying a prompt fails or clipboard access is unavailable
- **THEN** the page selects only that prompt and explains manual copying without announcing success

### Requirement: Project site publication
Only pushes to `main` SHALL publish the dedicated static site and its required assets and licenses to GitHub Pages. The repository SHALL document local preview and publication.

#### Scenario: Visit the deployed project
- **WHEN** a visitor opens `https://rocker-code.github.io/m2t/` after deployment
- **THEN** CSS, JavaScript, images and fonts load under `/m2t/` and the visitor can reach the configuration example

#### Scenario: Review before merge
- **WHEN** a pull request or a push outside `main` is processed
- **THEN** the Pages workflow performs no deployment
