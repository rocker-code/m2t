# Publishing Wiki documentation

## Historical activation of #32 (2026-11-20)

This record describes the then-private Wiki and authenticated #31 installer. See the [migration map](documentation-inventory.md). The original publication moved from the Home placeholder at `f3a2e27` by non-force push to `adc4eab04b5ba000de38e87cf9f1b6cd4da750c6`. An authenticated fresh clone confirmed **20 pages** by hash; browser readback returned HTTP 200 for all pages and verified 30 internal links and anchors. Reconciliation confirmed the same tip.

| Check | Result at activation |
| --- | --- |
| A1 / T1 | `README.md` matched `docs/README.quickstart.md`. Isolated installation, `m2t --help` and `m2t exec -- php -v` passed. The Magento example was illustrative. README covered Docker, GHCR and Composer. |
| A2 | README and [Installation](https://github.com/rocker-code/m2t/wiki/Installation) used authenticated main API installation/update via `scripts/install.sh` and `scripts/update.sh` at `24fccf0be06716e34f8a07d4c022f6381f3f9c87`. Skill and clone alternatives stayed on the Wiki. |
| A3 / T3 | #39, #46 and #47 reached `f0bc9c4a82e462038439ea4545303c80b96785d5` by non-force push and fetch. All 21 pages including [Home](https://github.com/rocker-code/m2t/wiki/Home) and [SQL](https://github.com/rocker-code/m2t/wiki/SQL-in-the-sandbox) rendered HTTP 200 and matched repository sources byte for byte. |
| A4 / T3 | 32 internal links and anchors passed. README and skill references to Wiki, [skill](https://github.com/rocker-code/m2t/blob/main/skills/m2t-integration-tests/SKILL.md) and [batches](https://github.com/rocker-code/m2t/blob/main/skills/m2t-integration-tests/batches.md) returned 200. Local review checked 45 Wiki and three repository links; new branch references needed post-PR readback. |
| A5 / T5 | Isolated HOME `/tmp/opencode/m2t-issue32-smoke-home` contained 28 files in `active/manifest.json` at `24fccf0`. CLI help and PHP version worked offline from the Wiki. A fresh OpenCode session with isolated XDG loaded `.config/opencode/skills/m2t-integration-tests` through `.local/share/m2t/active/skills/m2t-integration-tests`, including scripts and batches. [Codex was excluded](https://github.com/rocker-code/m2t/issues/32#issuecomment-7031619959) without changing #31. |
| A6 / T2 | Authenticated install and update both passed with real GHCR pull `ghcr.io/rocker-code/m2t-runner@sha256:83c79940cad8f18e1e645bae5b75a1a9908aa5d2ad4984d46270e2a1e56fa55e`. Personal installations remained untouched. |
| A7 / T4 | 21 original blocks plus SQL preserved limitations for GraphQL, exec, credentials and benchmarks. Diff against `origin/main` covered README, Wiki sources, docs, skill and OpenSpec. No tests, fixtures or runtime scripts were removed. |
| T6 | Failure handling was reviewed in `tasks.md` and this procedure without inducing remote failure. Missing access/readback required retaining the full README; after failed readback inspect tip, reconcile edits, correct only owned changes in a new commit and repeat checks. |

### Original procedure

After #31 scripts and matching image became available, operators checked installation/update, help and fresh OpenCode discovery in isolation. They reconciled post-baseline changes and verified all sections, examples and limitations before copying the reviewed quickstart to README. The skill retained offline essentials and frontmatter. Preparation notices could be removed and tasks 2.1/2.2 marked only on proof. OpenSpec validation and final diff review preceded archive and closure. PR #34 had merged; activation required a separate PR. This historical copy step no longer applies to the current README.

## Reconcile a separate Wiki checkout

Use an authorized account outside the main checkout. Preserve repository visibility. Keep tokens out of files, URLs, logs and conversations.

```sh
gh auth status
gh auth setup-git
git clone https://github.com/rocker-code/m2t.wiki.git m2t-wiki
git -C m2t-wiki log -1 --format='%H %s'
git -C m2t-wiki status --short
```

1. Verify any existing remote and preserve local changes. Use `git pull --ff-only` only on a clean checkout. An uninitialized Wiki requires an authorized first page through GitHub. Missing authentication blocks publication.
2. Record Wiki and source SHAs. Review every page, incoming link, Home, sidebar and footer. Reconcile remote-only and newer material before copying. Avoid blind replacements, unrelated deletions and `--delete`.
3. Compare README and Installation with the [current installer contract](installation-global.md), release assets, PATH, updates, rollback, credentials, skills and checkout alternatives. Adapt repository links and fragments for Wiki rendering. Ensure Home reaches every canonical page. Keep English forwarding pages for renamed published URLs.
4. Stage only reconciled pages and navigation by exact filename. Check links locally and review `git diff --cached --check`, `git diff --cached --stat` and `git diff --cached`. Keep scripts, fixtures, test data and specifications in the source repository. Commit the reviewed projection separately.
5. With separate Wiki write authorization after merge, compare merged sources and recheck remote tip. Reconcile and retest any drift. Publish by fast-forward only. Fetch and compare `git rev-parse HEAD` with `git rev-parse '@{upstream}'`. Verify a fresh clone and browser readback of Home, canonical pages, old URLs, internal links, heading fragments and repository references. Record UTC date, URLs, counts, merge and published revisions, results and access gaps in the PR. Correct failures by reviewed follow-up commits without overwriting others.

## English publication (#98)

| Local verification | Revision |
| --- | --- |
| Reviewed `docs/wiki/` sources | `686e127000e02be0ac606859d3602d53007d72c8` |
| Wiki baseline (candidate parent) | `8b82343be0cb6cea6c9fb9b6a68d82dd7e1554eb` |
| Unpublished Wiki candidate | `8fc508bb1e3cfe1574d52af5a7fb10146dfe7f05` |

The candidate contains 43 pages: 25 canonical pages matched the reviewed sources byte for byte, and all 18 English forwarding pages linked to their intended destinations. Publication and live readback are pending. Record the actual merge and published revisions and the live verification results in the PR. Keep [#98](https://github.com/rocker-code/m2t/issues/98) open until verified.
