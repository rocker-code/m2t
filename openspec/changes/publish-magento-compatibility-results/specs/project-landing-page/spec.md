# Spec Delta

## ADDED Requirements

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
The README SHALL provide a short English quick start with version-independent agent prompts, links to the workflow and profile policy, and scope limits. Reviewed Wiki sources SHALL explain branch changes, unavailable Docker, unsupported patches, interrupted downloads and safe retry using commands appropriate to the installed version.

#### Scenario: P5 Switch branches and recover a pull
- **WHEN** a reader follows the example after a branch change or failed pull
- **THEN** they can distinguish global installation and explicit updates from on-demand image preparation, identify verified image reuse without sharing paths and check isolated suite inputs before retrying
- **AND** guidance preserves incompatible or unowned state, separates cache reuse from test success and keeps historical 2.4.9 results distinct from current main evidence
