# Tasks

## 1. Collect and evaluate results

- [ ] 1.1 Verify the scanner digest and implement local scanning and report validation in a Python helper under `scripts/`. In `tests/installer/trivy_test.py` stub scanner processes and check explicit categories, local-only resolution, missing image, failed process, absent, malformed and mismatched reports. Assert three outcomes, target-specific errors, cleanup and failing exit.
- [ ] 1.2 Implement ownership and compatibility decisions. Test identical dependencies in fixture lockfiles and images, compatible HIGH and CRITICAL fixes, unresolved versus proven incompatible fixes, lower, unknown, unrated and unfixed warnings. Verify independent blocks for synthetic secrets in each target, owned vulnerabilities and Dockerfile failures.
- [ ] 1.3 Render the bounded English summary. Test clean, license-only, warning-only and mixed outcomes, counts, safe remediation and omitted details. Inject sentinel matches, excerpts and hostile metadata into reports and diagnostics and verify absence from stdout, stderr, summary and retained files even on failure.

## 2. Integrate contribution checks

- [ ] 2.1 Append the guarded step to `runner-image.yml`. Extend `tests/installer/image_publication_test.py` to exercise fork and same-repository PRs, main push, tag and dispatch including main. Check existing build reuse, permissions, no uploads or publication, prior failure propagation, release-wide scanner exclusion and unchanged job dependencies. Run focused installer tests.
- [ ] 2.2 Update `CONTRIBUTING.md` with `test`, coverage limits, private reproduction, review and escalation via `SECURITY.md`. Compare examples against policy tests and check links.

## 3. Remediate and prove current behavior

- [ ] 3.1 Address DS-0026 in runner, test and SSH Dockerfiles and DS-0002 in the SSH fixture. Adapt `tests/live/git_workflow.py` for non-root operation. Verify real probes, rescan configuration and run the live SSH workflow with local runner and SSH fixture images, checking push, authentication and cleanup.
- [ ] 3.2 Review fresh findings on all three targets. Correct owned issues, remove unnecessary dependencies and apply compatible security upgrades. Record supporting constraints, tests, mitigation and escalation for remaining risks. Verify affected runtime and distribution contracts; report unresolved blockers without bypassing the gate.

## 4. Qualify the combined Minimum correction

- [ ] 4.1 Verify the Ubuntu, GHSA, OpenSearch and Maven evidence in the design. Revise the search Dockerfile, version and labels together, pin upstream Guava JRE and failureaccess checksums and update `docs/installation-global.md` with provenance and reproduction. Check installed package versions, prior coordinate preservation, recipe identity and installer/publication tests.
- [ ] 4.2 Extend `tests/search-image-smoke.sh` and focused tests to verify every checksum failure independently, missing or ambiguous original JAR rejection, corrected JAR identities, module startup and unchanged runtime invariants. Rescan the final image to prove all three cited CVEs resolved.
- [ ] 4.3 Obtain independent comparative evidence against `3.10.0-m2t.1` using the design's repeated performance and stability checks and fresh/reused Magento integration and GraphQL workloads. Record identities, measurements, compatibility and review verdict. Stop qualification for missing, inconclusive or adverse evidence.

## 5. Verify integrated validation

- [ ] 5.1 Check discovery, fixture isolation, checkout mounts, tool versions and disk space. Run existing validation including installer discovery, `tests/run.sh`, runner and search smoke checks, checksum failure and Compose checks. Run the actual helper against those builds and inspect sanitized results and exit status.

## Workflow follow-up

- Verify hosted PR and main results when available, including fork behavior, resource cost and summary safety. Record unavailable events as pending. Never trigger publication to test exclusions.
