# Tasks

## 1. Page and prompts

- [ ] 1.1 Build the English page in `site/` from the pinned design with reviewed local assets and licenses. Compare section order, Git card, setup status, links and parsed configuration example against the previews and current project guides.
- [ ] 1.2 Implement the mobile menu, four-step walkthrough, FAQ, responsive layout and reduced motion. In Chrome at 1440 × 900 and 390 × 844, check keyboard navigation, visible focus, step controls and FAQ toggling, including reduced motion (P3).
- [ ] 1.3 Implement setup and task prompt controls. In Chrome, select Git workflow by keyboard, verify the read-only review request, exact copied text and success feedback, then deny clipboard access and check manual selection and instructions. Check setup copying separately (P2).

## 2. Project paths and publication

- [ ] 2.1 Add the Pages workflow and README preview/publication instructions. Validate workflow syntax, main-only push trigger, job permissions and artifact contents: only site files and licenses, excluding design sources and unrelated repository files.
- [ ] 2.2 Follow the documented local preview under `/m2t/` in Chrome. Check CSS, scripts, images and fonts load under that prefix and navigate to `.m2t/config.json`. Capture both P3 sizes, compare against the pinned previews, correct clipping, overflow or material differences and retain comparisons for the PR.

## Workflow follow-up

- After verification, archive and changelog, repeat local checks on clean final HEAD: strict OpenSpec validation, diff and workflow checks, local preview, P2 and P3. Record results and visual comparisons in the PR; verify existing `runner-image` CI on that SHA.
- After merge, the coordinator verifies the Pages deployment for the merged revision and repeats the asset and configuration smoke at `https://rocker-code.github.io/m2t/` (P1). Keep public verification pending until observed.
