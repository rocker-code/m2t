# Spec Delta

## ADDED Requirements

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

## MODIFIED Requirements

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
