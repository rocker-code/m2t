# Tasks

## 1. Documentation preparation
- [x] 1.1 Inventory all existing README sections and produce complete Wiki source pages; verify section preservation and links.
- [x] 1.2 Prepare short README with effective authenticated curl install/update commands from #31 and representative usage; review commands against installer behavior.
- [x] 1.3 Preserve essential offline skill instructions and fix only references with verified destinations; check package links.

## 2. Publication and activation
- [ ] 2.1 In a separate Wiki Git checkout, re-fetch remote `master` (read-only baseline `f3a2e27`, placeholder `Home.md`), reconcile any existing/concurrent content with the prepared pages, remove conditional preparation notices only from the published copy, and review the exact staged diff. Prove write authorization through a non-force push, fetch remote back and verify SHA, all pages, navigation, anchors and private access before any README removal. If write fails, leave the README unchanged.
- [ ] 2.2 Verify #31's merged scripts and published GHCR image against a clean authenticated install/update smoke, including CLI and skill discovery. Reconcile new main changes since `ed0aced` (#35 Composer auth in particular) in the prepared pages and short README; update stale preparation/commit references and links. Only after Wiki readback and smoke, activate the concise README, verify first-use commands, document remote SHA/URLs and smoke evidence, and archive the completed change.

## Workflow follow-up
- Until Wiki write/readback and authenticated installation evidence exist, retain the original README and leave 2.1/2.2 incomplete. PR #34 is already merged preparation; use a separate final-activation PR only after gates pass, and do not claim completion or archive an incomplete change.
