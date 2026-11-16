# Design

## Context

Preparation from PR #34 is merged into main at `d4de97b`; current base is `ed0aced`. A read-only authenticated clone of the separate `m2t.wiki.git` repository at `f3a2e27` found only `Home.md` with "Welcome to the m2t wiki!". Git read access does not prove Git write access. The Wiki is still unpublished; this is not permission to remove source content. #31 was merged at `0985c6f`; runner-image workflow run `43125210431` passed both test and publish jobs. An authenticated clean-environment installation/update smoke and actual image pull remain separate evidence gates.

## Goals / Non-Goals

Keep the operational path compact and preserve every useful section. No new documentation website, no removal of live specs/test inputs, no changes to runtime guarantees.

## Decisions

- Split current H2 sections into named pt-BR Wiki pages, retaining technical output and material limitations. Include an inventory mapping every removed section and validate links locally before publication.
- Relative repository references in pages must become GitHub repository links, and cross-page anchors must resolve to generated headings. Keep essential skill content offline.
- Author docs/wiki as reviewed sources, not a claim of publication. Prepare docs/README.quickstart.md as the exact replacement while Wiki access is blocked. Keep full README in place with a small link to the candidate. Final activation copies the verified candidate to README only after live pages can be fetched and inspected.
- Treat the Wiki as a separate Git repository with its own clean checkout and review: preserve the existing `Home.md` content if useful, compare the remote SHA immediately before writing, reconcile any intervening edits, stage only intended pages, then push without force and fetch/read back remote pages and anchors. Never make the repository public, request tokens in chat, or overwrite concurrent edits. Keep the source-repository worktree separate from the Wiki checkout and do not include Wiki commits in the source PR.
- Full #32 completion is blocked until Wiki write/publication/readback and the #31 authenticated smoke are proven. Keep tasks pending and any delivery claim explicit when proof is missing. Existing PR #34 is merged preparation, not an active PR for final activation.

## Risks / Trade-offs

Prepared pages duplicate content temporarily. This is required to preserve access until actual publication; retire duplication only after verification. Final curl URLs in main do not exist before #31 merge, so label candidate accordingly during review.

## Evidence Matrix

| Obligation | Evidence |
| --- | --- |
| Preserve content | section-to-page inventory and source comparison |
| Valid links | local Markdown link/anchor check and later authenticated live page inspection |
| Simple onboarding | candidate README review against installer contract |
| Offline skill | retain its essential instructions and existing script resources |
| Wiki published | compare remote base `f3a2e27` with latest remote, reconcile placeholder/concurrent edits, authenticated push and independent fetch/readback of all pages and anchors; write access unproved |
| #31 install/update | main scripts at `0985c6f`, successful test/publish run `43125210431`, plus pending authenticated smoke of curl, GHCR pull, CLI and agent discovery |
