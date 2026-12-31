# Spec Delta

## MODIFIED Requirements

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
