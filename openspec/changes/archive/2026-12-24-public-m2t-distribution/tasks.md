# Tasks

## 1. Prepare the release package

- [x] 1.1 Add the MIT license for M2T-owned code with verified attribution. Document the review of package, runner and search contents in `docs/installation-global.md`; verify that the inventory identifies third-party notices, redistribution obligations and any unresolved publication blockers.
- [x] 1.2 Build `m2t-<version>.tar.gz` and its `distribution.json` from the reviewed tagged inventory and exact image pair. Test the real archive for all required scripts, libraries, templates, Compose resources, search recipe, license files, modes, sizes and SHA-256 values.
- [x] 1.3 Test package exclusion with synthetic unclassified files, links, caches, private fixture markers, dumps and credential sentinels. Verify no private data, checkout runner sources or unrelated skills reach the public artifacts.
- [x] 1.4 Define the versioned `m2t-release.json` approval record and document both release asset names and fields. Check round trips against a synthetic package and reject mismatched revision, digest, size or schema.

## 2. Resolve and verify a public release

- [x] 2.1 Replace the authenticated bootstraps in `scripts/install.sh` and `scripts/update.sh` with equivalent version-controlled POSIX entry points. Exercise both under `sh` and `dash` without `gh`; test malformed or repeated arguments, empty/truncated script delivery and propagation of the initial download status.
- [x] 2.2 Resolve the official GitHub stable release or exact `--version` once. Use anonymous HTTP fixtures in `tests/installer/distribution_test.py` to verify stable selection despite newer prereleases or moving aliases, explicit prerelease selection, annotated tags and rejection of drafts, missing approval, legacy releases and conflicting identities.
- [x] 2.3 Verify trusted HTTPS origins and redirects, pinned asset metadata, SHA-256 and bounded archive inventory before executing packaged code. Test wrong hosts, altered bytes, excess sizes, traversal, links, duplicates, unsafe modes and missing files; assert that no candidate code ran or wrote outside staging on rejection.
- [x] 2.4 Replace Git tree/blob fixtures with release fixtures and assert a bounded request count independent of skill size. Inject timeouts, rate limits and response sentinels; verify nonzero status, safe English recovery or generic errors and no sensitive output on either stream (D3).
- [x] 2.5 Document the two `m2t.run` commands, exact version examples and prerequisites in README, `docs/README.quickstart.md`, `docs/installation-global.md` and `docs/wiki/Instalacao.md`. Exercise the documented commands against controlled transfers, including failure before shell execution, and label live access pending.

## 3. Activate the host CLI, skill and image pair

- [x] 3.1 Adapt `scripts/install.py` to the verified package and pull both official images by digest. Replace the no-search-pull expectation with assertions for both pulls on cold and warm installs, correct platform and labels, earlier compatible search recipe, runtime digest versus index, no service start and preserved runtime override (D1).
- [x] 3.2 Preserve locking, HOME/XDG paths, immutable version validation, `manifest.json`, `runner-image`, `search-image` and the single `active` switch. Test real installed help and skill paths, two worktrees, update to a second release, repeat, concurrent updates and continued access to prior resources (D1-D2).
- [x] 3.3 Inject second-image failure, mismatched recipe or runner revision, local tampering, destination conflict, failed help, interruption and link setup failure. Assert unchanged active bytes and targets, preserved foreign files and successful subsequent recovery; check the documented rollback procedure against the resulting layout (D3).
- [x] 3.4 Update official runner pull guidance in `image.sh` and `docs/wiki/Solucao-de-problemas.md`. Extend `tests/cli/vendor.bats` and installer coverage to distinguish public pull failure from an initialized project's missing fixed-HOME Composer file; verify exit 70, private diagnostic and bounded output without login advice (D4).
- [x] 3.5 Align `skills/m2t-integration-tests/SKILL.md` and `tests/installer/agent_guidance_test.py` with external install/update and PATH recovery. Verify both installed skill copies contain the reviewed guidance and preserve credential handling, with fresh-session evidence recorded separately.

## 4. Bind the candidate to existing release checks

- [x] 4.1 Pass the exact candidate archive and expected checksum between authorized tag jobs in `runner-image.yml`. Extend `scripts/smoke-released-search.sh` to install the pinned candidate before publication; verify with `tests/installer/image_publication_test.py` that the read-only consumer still checks its installed manifest, private fixture, JUnit, run and running search digest.
- [x] 4.2 Extend `scripts/release-images.py` and workflow checks to require the package checksum, revision, both image digests, composition review and existing scan and proof results before approval and alias promotion. Test changed bytes, mismatched receipts, missing checks and older retries with zero registry writes.
- [x] 4.3 Prepare only the proved archive and sanitized approval record for operator handoff. Verify tag-only permissions, unchanged read-only consumer access, absence of a new release writer, and no publication or secrets in PR, main and manual validation. Document the handoff and independent GitHub stable selection in the release guide and `docs/wiki/Imagem-do-runner.md`.

## 5. Verify distribution readiness

- [x] 5.1 Provide a repeatable anonymous smoke procedure with disposable HOME/XDG and Docker configuration, an initially clean image store and no credentials, helpers, fixtures or overrides. Test it with simulated endpoints and check that it records sanitized URLs, commands, version, revision, SHA-256, digests, statuses, CLI help and both skill destinations without asserting live availability.
- [x] 5.2 Run the distribution shell checks, installer and publication suites, agent guidance tests and relevant CLI suites together. Record D1-D4 outcomes, any unavailable checks and separate pending public and agent evidence; verify the documentation makes no unsupported availability claim.

## Workflow follow-up

- Reconcile the open #31 `global-distribution` delta with the canonical baseline before any future spec synchronization. Preserve the public contract if the older change is archived later.
- Public release creation, visibility changes, DNS, deployment and Wiki publication require separate authorization. Once authorized artifacts and routes exist, record effective commands and metadata before the anonymous consumer check.
- Require real anonymous install, pinned selection, update and repeat evidence before announcing availability. Record fresh OpenCode and Codex discovery separately for each tested agent; keep missing evidence pending.
