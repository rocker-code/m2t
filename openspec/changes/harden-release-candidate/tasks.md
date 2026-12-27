# Tasks

## 1. Runner contents and tool compatibility (R)

- [x] 1.1 Extend `tests/image-smoke.sh` to check individual runtime tools, PHP module loading and representative dynamic features, notices and absence of build packages, headers and installer. Confirm the new exclusion checks detect the original dependency set using a local reference inventory.
- [x] 1.2 Separate build and runtime in `runner/Dockerfile` as designed. On a locally built Linux amd64 image run the smoke, inspect all shipped layers and installed package versions, verify library resolution and compare size and component inventories with the reference. Record any remaining exposure privately.
- [x] 1.3 Adapt `tests/live/hooks.sh` to build PCOV separately for the same PHP ABI. Document the custom image approach in `docs/wiki/Ferramentas-PHP-e-hooks.md`. Run the fixture with `M2T_RUNNER_IMAGE` and `tests/live/php-runtime.py` with `M2T_TEST_RUNNER_IMAGE` pointing to the candidate; prove stock rejection and custom hook success.

## 2. Search recipe decision (S)

- [ ] 2.1 Reconcile the coordinator's Ubuntu, Guava and reference evidence with the baseline recipe. Record the package comparison and decision. Without a viable OS-only fix, verify the original tree ID and report outstanding findings. Stop and report any customization or performance risk.
- [ ] 2.2 If viable, evaluate only the OS fix with a fresh recipe revision and aligned labels. Run `tests/search-image-smoke.sh` for the image and `--checksum-failure`, the comparative measurements and fresh/reused workload in the design. Retain the change and update the guide only on passing evidence; otherwise document unchanged tree and hold. Verify the package and runner still pair with the selected recipe.

## 3. Candidate evidence binding (A)

- [x] 3.1 Extend `tests/installer/image_publication_test.py` with realistic subject-bearing layouts for both images. Exercise accepted new/reused layouts and missing, empty, malformed, mixed or mismatched subjects in either predicate, including a later valid statement. Prove rejection before any registry write.
- [x] 3.2 Update local export naming and validation in `scripts/release-images.py`. Run the focused publication tests and check real named local OCI output plus digest-preserved reuse against `local_image()` without invoking tag jobs. Verify subjects against manifests, unchanged index/scan safeguards and no write flags.

## 4. Operator review and local integration (E, R, A, S)

- [x] 4.1 Update `docs/installation-global.md` with the actual runtime inventory, attestation checks and private review procedure from the design. Verify notice paths and trace a synthetic component from binary to source and modifications; show how missing delivery evidence blocks approval. Check links and public package boundaries.
- [ ] 4.2 Rehearse the review on isolated local candidate layouts and package fixtures. Reconcile layer, notice, component and available scan evidence with the matrix. Record coverage gaps, unresolved risks and source delivery blockers privately. Confirm encrypted evidence and two-file handoff tests pass without any real approval.
- [ ] 4.3 After focused checks, verify fixture discovery, Docker resource isolation (including shared `:dev` tags), tooling and selected checkout. Run `python3 -B -m unittest discover -s tests/installer -p '*_test.py'`, `tests/run.sh`, runner smoke and `tests/compose-config.sh` on the candidate. Validate the change strictly and record results, identities and pending proof by matrix ID.

## Workflow follow-up

- Preserve the distribution hold. Any later authorized preparation requires fresh evidence for the actual revision, package and image digests. Local results grant no approval, release rights or public availability claim.
