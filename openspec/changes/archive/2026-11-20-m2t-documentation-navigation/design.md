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
- A successful push without successful independent remote readback is not verified publication. Hold README activation, inspect the remote tip and actual pages without overwriting concurrent edits, then repair or revert only the intended Wiki changes through a reviewed, non-force follow-up commit if necessary. Repeat fetch/readback and link verification; if access remains unavailable or reconciliation is unsafe, keep the README intact and report the precise blocker.
- Full #32 completion is blocked until Wiki write/publication/readback and the #31 authenticated smoke are proven. Keep tasks pending and any delivery claim explicit when proof is missing. Existing PR #34 is merged preparation, not an active PR for final activation.
- The owner's [DECISION] on #32 (20/11/2026) narrows this issue's agent-discovery
  proof to a fresh OpenCode session. Codex execution/discovery is not a gate,
  must not be claimed, and is not removed from the already-delivered #31
  installer contract. Distinguish discovering the installed immutable package
  from discovering an unrelated skill preview.

## Risks / Trade-offs

Prepared pages duplicate content temporarily. This is required to preserve access until actual publication; retire duplication only after verification. #31 has merged, but the prepared Wiki pages and publication procedure still contain pre-merge wording: reconcile `docs/wiki-publication.md`, `docs/wiki/Instalacao.md`, and related notices during Apply against main and the authenticated smoke before publication.

## Evidence Matrix

Record each row's **result and artifact** (SHA, command/log with secrets redacted, verified URL or diff) in the final PR/issue; prepared files and CI alone are not proof of remote publication or authenticated operation.

| Issue acceptance criterion | Verification and evidence artifact |
| --- | --- |
| A1 README alone enables install, update and first use | T1/T2 clean authenticated walkthrough, first CLI command and final README diff; record redacted command results and environment prerequisites |
| A2 One default global install/update path | Review final README and `docs/wiki/Instalacao.md` against merged `scripts/install.sh`/`scripts/update.sh`; record link/command audit with clone/skills.sh labelled alternatives |
| A3 Removed content published and accessible to private-repo readers | Inventoried 21 sections → 20 pages; Wiki commit SHA, remote fetch/readback and authenticated page URLs for a permitted reader; do not accept a local copy as proof |
| A4 Index, links, anchors and skill references resolve | T3 authenticated navigation and link/anchor results against the *published* SHA, including Home and skill; record checked URL list/result |
| A5 Installed agent instructions remain usable offline | T5 installed-package smoke with Wiki/network unavailable, packaged scripts and skill resources inspected; record result and package revision |
| A6 Commands match delivered install/update and do not promise pending behavior | T1/T2 authenticated curl install/update, actual GHCR pull/digest/revision, CLI `--help`, fresh OpenCode discovery of the installed package; record redacted outputs plus main/image revisions and limitations audit. No Codex execution claim |
| A7 Benchmark/tests/OpenSpec remain versioned; limitations preserved | T4 inventory/source diff, unchanged executable sources and reviewed GraphQL/exec/privacy/vendor limitations; record file diff and checklist |

| Issue scenario | Proving result/artifact |
| --- | --- |
| T1 README-only first use | Clean authenticated install and first command with prerequisites; redacted smoke log |
| T2 Authenticated update | Published update URL via curl pipeline, GHCR pull and revision/digest check, CLI and fresh OpenCode skill discovery; redacted smoke log |
| T3 Links and anchors | Authenticated readback of every published Wiki page and checked README/skill URLs and anchors; remote SHA and URL report |
| T4 Preserve source/limitations | 21-section inventory comparison and reviewed source diff; preservation checklist |
| T5 Offline installed CLI/skill | Smoke without Wiki access; package manifest/resource and CLI evidence |
| T6 No Wiki write or post-push readback | Procedural failure-path review (or safely observed failure): no README truncation; remote-tip inspection and, after a successful push with failed readback, reviewed non-force repair/revert preserving concurrent edits; failure/recovery record |
