# Tasks

## 1. Documentation preparation
- [x] 1.1 Inventory all existing README sections and produce complete Wiki source pages; verify section preservation and links.
- [x] 1.2 Prepare short README with effective authenticated curl install/update commands from #31 and representative usage; review commands against installer behavior.
- [x] 1.3 Preserve essential offline skill instructions and fix only references with verified destinations; check package links.

## 2. Publication and activation
- [x] 2.1 In a separate Wiki Git checkout, re-fetch remote `master` (read-only baseline `f3a2e27`, placeholder `Home.md`), reconcile any existing/concurrent content with the prepared pages, remove conditional preparation notices only from the published copy, and review the exact staged diff. Prove write authorization through a non-force push, fetch remote back and verify SHA, all pages, navigation, anchors and private access before any README removal. If write fails, leave README unchanged. If push succeeds but readback fails, also hold README, inspect remote tip, then repair/revert only intended changes via reviewed non-force commit preserving concurrent edits and repeat verification; report unresolved failures rather than assuming publication.
- [x] 2.2 Verify #31's merged scripts and published GHCR image against a clean authenticated install/update smoke (actual GHCR pull/digest, CLI and fresh OpenCode skill discovery of the installed package; no Codex execution required per #32 [DECISION]). Reconcile new main changes since `ed0aced` (#35 Composer auth in particular) in prepared pages, `docs/wiki-publication.md`, `docs/wiki/Instalacao.md` and short README; remove obsolete pre-merge claims and update stale references/links. Verify offline installed CLI/skill use and the no-Wiki-write failure path. Only after Wiki readback and smoke, activate the concise README, verify first-use commands, record per-criterion A1–A7 and per-scenario T1–T6 results/artifacts from the design matrix (including remote SHA/URLs), then archive the completed change.

## Workflow follow-up
- Wiki write/readback and authenticated installation evidence are recorded in `docs/wiki-publication.md`; README activation is now in this feature branch. PR #34 is already merged preparation; use a separate final-activation PR.
