# Design

## Context

Current README/skill inspected at main 41f4fee. Wiki metadata enabled, but shell GitHub credentials absent; git ls-remote of m2t.wiki.git fails for authentication and browser shows signed-out 404. The GitHub connector supports repository files/PRs but no Wiki operations. This is a publication blocker, not permission to remove unpublished content.

## Goals / Non-Goals

Keep the operational path compact and preserve every useful section. No new documentation website, no removal of live specs/test inputs, no changes to runtime guarantees.

## Decisions

- Split current H2 sections into named pt-BR Wiki pages, retaining technical output and material limitations. Include an inventory mapping every removed section and validate links locally before publication.
- Relative repository references in pages must become GitHub repository links, and cross-page anchors must resolve to generated headings. Keep essential skill content offline.
- Author docs/wiki as reviewed sources, not a claim of publication. Prepare docs/README.quickstart.md as the exact replacement while Wiki access is blocked. Keep full README in place with a small link to the candidate. Final activation copies the verified candidate to README only after live pages can be fetched and inspected.
- Provide a publish procedure using the user's authenticated wiki Git checkout; never make repository public, request tokens in chat, or overwrite existing Wiki pages without reading/reconciling them.
- Full #32 completion is blocked on Wiki access and #31's effective delivery. Keep tasks pending and draft PR explicit when proof is missing.

## Risks / Trade-offs

Prepared pages duplicate content temporarily. This is required to preserve access until actual publication; retire duplication only after verification. Final curl URLs in main do not exist before #31 merge, so label candidate accordingly during review.

## Evidence Matrix

| Obligation | Evidence |
| --- | --- |
| Preserve content | section-to-page inventory and source comparison |
| Valid links | local Markdown link/anchor check and later authenticated live page inspection |
| Simple onboarding | candidate README review against installer contract |
| Offline skill | retain its essential instructions and existing script resources |
| Wiki published | actual authenticated push and fetch required; currently blocked |
