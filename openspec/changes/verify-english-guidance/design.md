# Design

## Context

At main `f9a46ca` and Wiki `8b82343`, 17 of 21 shared files differ. Persistent environments, Doctor, E2E and CI exist only among the 25 repository sources. The #32 record describes an earlier 20-page publication. Tests extract Markdown content, and the site template still links to the old Configuration path.

## Goals / Non-Goals

**Goals:** Make each claim traceable to its revision, preserve executable guidance and make both new and former Wiki addresses usable.

**Non-Goals:** Changing runtime behavior, shipping #121–#127, publishing packages or images, rewriting history, changing policy or adding languages.

## Decisions

1. Use #98's file tables as a checklist alongside a fresh tracked inventory. For each path classify current, released or historical text; compare with matching code/tests, published assets or dated sources; correct before translating. Keep accurate English. Group identical checks in the PR with explicit paths, evidence and disposition. Automated substitution would corrupt quotations, fixtures and localized text.
2. Reconcile both sides before renaming. Resolve differing hunks and remote additions, check normalized slug collisions, and keep one English canonical source per page. Use English forwarding pages for renamed published URLs in the Wiki. Adapt repository links for Wiki rendering where necessary and compare against that reviewed projection. Test both heading fragments and navigation.
3. Stage publication in two repositories. After source review the coordinator prepares a separate unpublished Wiki commit on the verified Wiki tip. Before the main PR, append the verified documentation source revision, Wiki candidate SHA and separate canonical/forwarding counts to `docs/wiki-publication.md`, preserving #32. Label the candidate pending and point to the PR for the final record. A guide cannot contain its own future merge SHA.
4. Reference #98 without auto-close. After merge the coordinator confirms merged sources still match, rechecks the remote tip, publishes by fast-forward with separate permission, reads back the revision and crawls live content. Record actual merge and published SHAs, counts and checks in the PR. Close only after successful verification.

## Risks / Trade-offs

- Concurrent edits or rejected push → preserve both histories, reconcile, refresh candidate evidence and repeat checks. Record access gaps or changed revisions in the PR and leave #98 open. Correct published errors with a reviewed follow-up commit.
- Translation can invalidate examples and contracts → retain JSON fences, shell commands, IDs, flags, measurements, dates, legal text and UTF-8 samples. Change human text and matching assertions together; regenerate from catalogs.

## Evidence matrix

All checks pending. IDs refer to #98 verification rows. Run focused consumers before broader required gates on the final candidate.

| IDs | Boundary and failure | Proof |
| --- | --- | --- |
| 1, 8 | Hidden or mixed prose, rewritten history, stale English | Tracked scan with exceptions; compare CI, Runner image and a dated changelog entry to their sources |
| 2 | README recovery, old slugs or fragments break | Local link and anchor crawl, projected Wiki diff, post-merge live inventory, navigation and forwarder checks |
| 3 | Benchmark report wording changes metrics | `tests/benchmark/report_test.py`, affected CLI assertions and structured output comparison |
| 4 | `scripts/site/index.html` link or locale regression | Renderer check, `tests/site/render_test.py` and `pages_test.py` across 16 routes, RTL, prompts, stable fallback and sitemap |
| 5 | Heading delimiters or JSON extraction fail | `tests/installer/{agent_guidance,bootstrap}_test.py`, `tests/cli/{worktree,groups}.bats` against Configuration and batches |
| 6 | Cleanup or interrupt destroys state | `tests/cli/environment-lifecycle.bats` disposable scoped preview, non-TTY rejection and confirmation; `tests/cli/logs_follow.py` reader exits 130 while run continues |
| 7 | Release gates, digests or CI scope drift | `tests/installer/{image_publication,distribution,workflow_auth}_test.py`, `tests/ci/consumer_test.py`, compare summaries and protected-tag conditions without publication |
