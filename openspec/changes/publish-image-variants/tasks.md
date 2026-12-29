## 1. Build and validate distinct images

- [ ] 1.1 B2: Derive the plan from tagged matrix bytes and reviewed service pins. Extend `tests/installer/image_publication_test.py` with all three profiles; assert nine IDs, one search build, five upstream pins and rejection of unsupported inputs.
- [ ] 1.2 B1: Parameterize the runner, local build keys and `tests/image-smoke.sh`. Build and inspect each minor on linux/amd64; reject a deliberately wrong minor and verify Composer, extensions, limits, UID, tools, notices, OPcache, absence of build tools and project PHPUnit.
- [ ] 1.3 B1/B2: Wire the plan into read-only `runner-image.yml`, document local invocation and reuse php84 for existing consumers. Run `tests/search-image-smoke.sh` including checksum failure, verify build counts and preserve all existing checks including #99 where enabled.

## 2. Package and protect the catalog

- [ ] 2.1 B3: Generate and strictly validate the design's catalog in `package_release.py` and `distribution.py`. Extend `package_test.py` with tagged fixtures, malformed/duplicate keys, missing ID, incorrect schema, repository, revision, platform, pair and byte tampering. Document fields, trusted pins and example output in the operator guide; verify the example against a fixture.
- [ ] 2.2 B5: Regenerate install/update bootstraps and check `bootstrap_test.py` and `distribution_test.py` with disposable HOME and stubbed registry. Verify historical inventories, new package installation, exact pair files, repeat update and rollback on corruption.
- [ ] 2.3 B3: Extend `release-images.py`, sealed evidence and `release_artifacts.py` to cover exact smoked layouts and catalog. Exercise frozen artifacts and reused Minimum in `image_publication_test.py`; substitute a bad non-default digest, revision, subject, security result or failed smoke and assert zero publication writes.
- [ ] 2.4 B4: Extend workflow, publication and delivery guards. Rehearse protected events with stubbed Actions and registry in `image_publication_test.py` and `workflow_auth_test.py`; check read-only PR permissions, tag movement, interrupted retry, conflict, anonymous pulls, failed readback and stable/prerelease rules. Document recovery and reader rollout.

## 3. Prove the installed transition

- [ ] 3.1 B5: Update `scripts/smoke-released-search.sh`, `verify-consumer-search.py` and receipt handling. Extend installed fixture and live observation tests for both acquisition timings, private checkout, matching 2.4.9 GraphQL results, wrong running digest and stale build/attempt rejection.
- [ ] 3.2 B1–B5: Run the focused samples below before broad validation, then reproduce the affected required workflow locally. Record results, elapsed time, disk usage, remaining hosted obligations and security coverage against the effective base.

## Evidence and preflight

Before expensive runs confirm test discovery, actual worktree mounts, Docker/Compose/build tools, architecture, storage, available pinned inputs, effective workflow permissions and isolated tags, caches, HOME and cleanup ownership. Check installed tool versions against applicable locks; no Magento vendor tree is required for stub tests. Stop on missing prerequisites.

| ID | Focused sample before broad runs | Separate delivery evidence |
| --- | --- | --- |
| B1 | One non-default runtime and wrong-minor smoke | All three actual runtimes in read-only CI |
| B2 | Shared search plan and existing recipe reuse test | Startup, checksum rejection and upstream digest inspection |
| B3 | Corrupt one non-default ID in a sealed fixture | Full package and publication suites |
| B4 | PR permissions and simulated interrupted tag with missing anonymous digest | Hosted PR on final SHA; actual protected run only under separate release authority |
| B5 | Isolated installed pair and mismatched live observation | Real private fixture and anonymous release proof deferred to authorized release |

## Workflow follow-up

- Confirm final contract and sanitized verification output on #139 before downstream installer integration. Require public reader readiness before release. Simulations do not establish public availability.
