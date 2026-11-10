# Planning evidence — issue #25

## Provenance and review

- Issue: https://github.com/rocker-code/m2t/issues/25 (open, zero comments at planning refresh); base `1a8155e1113c78e2e2e33148e764f339d6c580be`; milestone 2, run `wf-20261110T234905Z-1fab89d2`.
- Issue audit: `test`/`graphql` require `src/composer.json` and `src/dev/tests/integration` in `worktree.sh`; vendor key and installer require `src/` and auth in `vendor.sh`/`m2t-vendor-build`; `instance.yaml` launches Magento dependencies. `runner/Dockerfile` supplies PHP, Composer, Git and rsync. Existing read-only snapshot exclusion contract is `openspec/specs/worktree-snapshot-boundaries/spec.md`; test v1 registry is `openspec/specs/test-run-registry/spec.md`. #24 is independently plannable, #26 depends on #25. No PR linked to #25 found at refresh.
- Audit conclusion `READY FOR EXPLORE`; exploration used the installed `openspec-explore` skill and official OpenSpec `list`, `context`, `status`, `instructions` commands (there is no slash-command dispatcher exposed in this worker's tool interface). After issue refresh, `issue-ready` checklist passed: objective, observability, scope/non-goals, source and native mechanisms, read/write and Git authority, errors, compatibility, dependencies and proving tests explicitly covered; no unresolved `[QUESTION]`. The issue's owner-approved observability decision is in its body; there are no comments.
- Inline review of exact proposal: `exec` is additive; legacy test/GraphQL cache keys, existing CLI ownership and run-v1 contract untouched. Explicit `--write` and `--git` are required for host edits/index; stage output never logs arbitrary argv/auth. Two distinct Git metadata paths, protected vendor and no host HOME/socket are explicit. Trade-offs about untrusted consumer code, path repository compatibility, non-TTY streams and UID mapping are recorded in design. Independent review by parent is welcome before Apply, but this planning writer did not run a separate agent.
- Official validation on this proposal's exact files: `openspec validate container-php-exec-issue-25 --strict --no-interactive --json` returned `valid: true`, `passed: 1`, `failed: 0`, `issues: []`. Initial validation reported two overlong requirement descriptions; both were shortened and the strict command rerun successfully. Planning was review/validation only, with no tests or production implementation.

## Requirement → boundary → proving evidence plan

| Issue / scenario | Boundary and risk | Layer and existing/new check | Apply prerequisite |
| --- | --- | --- | --- |
| T1 root/src, Composer validate and PHP -v | Generic CLI discovery and lightweight Docker | New CLI Bats + Docker project fixture; existing `tests/cli/worktree.bats` preserves Magento resolver | Docker daemon, image; no Magento services |
| T2 literal argv/shell explicit | CLI → Docker argv, injection | New Bats argv stub + real Docker echo argv | Docker for smoke |
| T3 failed tool, signal/stdin/TTY | Docker transport and first functional exit | New Bats status + Docker pipe, interactive SIGINT | Interactive terminal for TTY check |
| T4 isolated/write/Git linked worktree | Real source owner, index/common-dir and metadata authority | Temp Git repository with linked worktree + real Docker, inspect file modes/index before/after | Disposable git fixture, writable host temp dir |
| T5 compatible/incompatible vendor; failures | Shared immutable cache and distinct preparation failure | Extend `tests/cli/vendor.bats`, `tests/runner/snapshot.bats` patterns; Docker public Composer lock and changed lock | Isolated Docker volumes and network for Composer build |
| Credential protection | Preparation-only env, no home/socket | Extend no-credentials pattern with synthetic auth and child env inspection; negative mount checks | Never use real tokens in output |
| OBS1 default live pipe progress | Host/runner stages and streams before exit | Extend `tests/cli/progress.bats`, slow failing real Docker tool, capture prefix before exit | Pipe without TTY; synthetic long-running fixture |
| Regression | `test`/`graphql` unchanged | `tests/run.sh` all Bats, `tests/image-smoke.sh`, targeted existing suite | Docker available; preserve existing checks |

Focused feedback should use the affected Bats files while developing, then the full `tests/run.sh` before implementation commit. Smoke examples must use disposable independent projects, Docker resources and synthetic credentials; never run another worker's shared Magento services. The `tests/run.sh` runner builds two images, so record actual setup and elapsed time. No tests were executed in planning. On Apply, reconcile #24 changes if merged and update proposal/review if they materially alter the validated boundary.
