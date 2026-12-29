# Documentation migration inventory

Historical #32 map: original README `41f4fee`, snapshot and approved `m2t-documentation-navigation` proposal `d24a666`. The complete README remained until Wiki readback and installation smoke. The short candidate then replaced it on the issue branch. Original SHA-256 values cover each block including subsections, examples, results and limitations before link adaptation. Section titles below are translated; links point to current destinations.

| Original section | Baseline lines | Current destination | Original SHA-256 |
| --- | --- | --- | --- |
| M2T: isolated Magento 2 integration tests per worktree | 1–22 | [Home](wiki/Home.md) | `87fa65fefd972a98d9edf6073ffd96fa8fbe5937d4befdb13534d6877bd9922f` |
| Contents | 23–46 | [Home](wiki/Home.md) | `4215c160340652112ee360c8dc4023bc5c9b867ee4815c278e12a1fb605a9e03` |
| Requirements | 47–69 | [Requirements](wiki/Requirements.md) | `d18d9e19abc97cf1049c1c3987af170f5a628817060847b87575582a94b33e6c` |
| Installation | 70–197 | [Installation](wiki/Installation.md) | `c588c14ed53c20fcee4a74d5e53fd92b15c7713acf9ef02a3dc4ea66d8eb6528` |
| First use, step by step | 198–244 | [First-use](wiki/First-use.md) | `2f29e2a16f75bb0e92f7b92d6e182bb768f9669cd2f7039b608f290c4a07c443` |
| Generic PHP tools (`m2t exec`) | 245–333 | [PHP-tools-and-hooks](wiki/PHP-tools-and-hooks.md) | `c5f5d4e9e8a5375438746ddfc338be24a4ea1ec40fef8fdeed1ddc798087c303` |
| Daily use | 334–443 | [Daily-use](wiki/Daily-use.md) | `ea80cd76acba5b6f94bd8aeeef7ac244f81a5adea4ad668987a7ea26cc297212` |
| Run history | 444–503 | [Run-history](wiki/Run-history.md) | `b4e211ec3644c5694f06b8604ffe34842ed2b6841ec4e731cea4d0b5273cf883` |
| Using agents | 504–518 | [Agents](wiki/Agents.md) | `6b789068ec979b0741ed2c00de1c183aefc8dd508ed10e2e61c05a3ce13b7e1a` |
| Common workflows | 519–553 | [Common-workflows](wiki/Common-workflows.md) | `dedd4b6bd0a86fd031cccb160f4e7d92e4d5b727362a388b0b30506d40a48979` |
| Command reference | 554–578 | [Commands](wiki/Commands.md) | `5e9d1d8d978808c2f6fbf404c90c53259a1b3a7c1904a3580262bb9bf552c0fe` |
| Exit codes | 579–594 | [Exit-codes](wiki/Exit-codes.md) | `fe59a0a8f76cd3eaad1f03e839c65cff907bede87bea82d36c993aab48c3fcc8` |
| Configuration | 595–617 | [Configuration](wiki/Configuration.md) | `0388e4d547ea8aa248480a1e47355fbd39c4bc57f702d0cefb28a2407a9a5ebf` |
| Runner image and pipeline | 618–649 | [Runner-image](wiki/Runner-image.md) | `6c35ec9355e873e77e1091b9aebc60fb3cc781fd654c7cb6e45045d00ed0f699` |
| Pipeline benchmark | 650–744 | [Benchmark](wiki/Benchmark.md) | `9e15a6fd6946ab015db1a972a6b03346f3ed6d5e7ab7ad0e2c5650a63176ed16` |
| Resources and measurements | 745–764 | [Resources-and-measurements](wiki/Resources-and-measurements.md) | `d381def9033f405fbded4739f4a4d914bdc8bda1605e451ee33cf173bdb3fcd6` |
| Troubleshooting | 765–782 | [Troubleshooting](wiki/Troubleshooting.md) | `cc335464aa73b30a056cc3c994e6c0a9a895f8d86baafb978f9da3c65e8f4015` |
| How it works | 783–817 | [Architecture](wiki/Architecture.md) | `a19f126cbd2e44809f63915d82bc697ab146f7093481e91bb3b74e160241f9ad` |
| Development | 818–847 | [Development](wiki/Development.md) | `07af5be9fcf4861435560a53dc0aecab5217cc9ac6a02f0eea6872a93c01a234` |
| Project status | 848–857 | [Project-status](wiki/Project-status.md) | `cf8a39a06b5b7dd9d94c93c7a230520a50f93f4eb25569d7b65c1dc3ba2aa179` |
| GraphQL functional sandbox (experimental, issue #9) | 858–975 | [GraphQL](wiki/GraphQL.md) | `ba2a3e773070d8181a1074c9b16d59624373f82c57c4839ec2b7a6ce398d059c` |

## Historical coverage and checks

* Original preparation compared the README with `d24a666:README.md` after removing only the extra preparation notice. All 21 blocks matched 20 pages in order after normalizing Markdown destinations. Home added navigation for tools, benchmark and GraphQL. Home and Installation added the #31 global path; Configuration clarified runner selection.
* Installation retained skill/clone alternatives, credentials, GHCR login, verification, updates and uninstall guidance under the then-current [global contract](installation-global.md). PHP tools, daily use, history and GraphQL retained access, credential, isolation, coverage, equivalence, zero-test, clock, retention, diagnostics and delivery caveats. Status and benchmark measurements belong to that baseline.
* The distributed skill retained name, frontmatter, packaged scripts and offline instructions. #31 distinguished global digest from legacy skill `:main`; `batches.md` was unchanged. Tests, OpenSpec, fixtures and executable data stayed in place. Code paths referenced the checkout. `docs/benchmark/` stayed in the repository without unpublished dependencies.
* Local preparation checked 99 references in 25 files against sources and headings. `git diff --check` and `openspec validate m2t-documentation-navigation --strict --json` passed with `skip_specs: true` for unchanged behavior.
* The initial Home placeholder was reconciled at `adc4eab04b5ba000de38e87cf9f1b6cd4da750c6`. Authenticated clone and browser checks on 2026-11-20 confirmed 20 pages and 30 links with anchors. Later #39 agent guidance, #46 output and #47 [SQL](wiki/SQL-in-the-sandbox.md) reached `f0bc9c4`, with 21/21 pages and 32 links. Original hashes describe only the baseline.
* See the [quickstart](README.quickstart.md) and [publication record](wiki-publication.md) for subsequent install/update and fresh OpenCode discovery evidence. [Codex was outside #32](https://github.com/rocker-code/m2t/issues/32#issuecomment-7031619959).

The current [Home](wiki/Home.md) also indexes [persistent environments](wiki/Persistent-environments.md), [Doctor resources](wiki/Doctor-resources.md), [E2E](wiki/E2E.md) and [CI](wiki/CI.md).
