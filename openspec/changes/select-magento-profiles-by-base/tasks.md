# Tasks

## 1. Shared policy and exact product evidence

- [ ] 1.1 Replace `versions` with plain `base` in `compatibility.json` (schema 2, revision 2). Update `compatibility.py` to validate the whole policy and index by base. Extend `PolicyTest` for all profiles, duplicate bases with distinct patch fixtures, invalid bases, fixture mismatches, wrong types, revisions and variant references; require `invalid_matrix` (V8).
- [ ] 1.2 Match the validated triple after exact reconciliation and return the detected pin. Extend `ResolutionTest` for all #254 examples across source, requirements and locks, including `2.4.9-p123`, both products, patch-sensitive conflicts/ranges, malformed suffixes and unlisted bases. Verify complete results, errors, no writes and no process or network use in `compatibility_test.py` (V2–V3, V5–V7).
- [ ] 1.3 Replace exact-patch remediation with supported-base guidance. Update `skills/m2t-integration-tests/compatibility.md` coverage, evidence and result example; compare to real resolver output and retain historical measurements (V5, V10).

## 2. Initialization and suite selection

- [ ] 2.1 Extend `tests/cli/init.bats` for clean `src/` product pins at `2.4.8-p4` in human and JSON modes, inferred and explicit roots, and warm repetition. Assert `src`, exact version, `m248`, expected cold image counts, no warm pulls/builds and preserved project bytes. Verify exit 78 without acquisition or publication on unlisted bases and conflicting evidence (V1, V5, V7).
- [ ] 2.2 Exercise the V4 switch sequence through repeated init and initialized `unit`, `test` and `graphql` without depending on another init. Use CLI fixtures with real selection and stubbed infrastructure. Check exact runtime inputs, profile/runner/service choices and reuse; retain independent mismatch failures in `tests/runner/unit.bats` and check the revised diagnostic in `tests/cli/unit.bats` (V4–V5).
- [ ] 2.3 Align `cli.sh` help, packaged `SKILL.md`, README, `docs/README.quickstart.md` and `docs/wiki/Troubleshooting.md` with the observed CLI behavior. Check links and human/JSON examples, branch recovery and installed-version caveats; distinguish profile selection from successful tests (V1, V5, V10).

## 3. Package and bootstrap compatibility

- [ ] 3.1 Align the current image plan, `scripts/distribution.py` policy verifier and catalog with revision 2. Check `scripts/package_release.py` and `scripts/release-images.py` consumers retain nine unique IDs. Extend `package_test.py` to reject corrupt tagged policies without an archive and compare isolated checkout/unpacked results and errors for V8–V9.
- [ ] 3.2 Bind revision-1 catalog verification to the exact published `0.4.3` version and commit, keeping pre-catalog releases separate. Regenerate `scripts/install.sh` and `scripts/update.sh` using `scripts/render-bootstrap.py`. Verify generated parity in `bootstrap_test.py` and check shell syntax with `sh` and `dash` (V9).
- [ ] 3.3 Extend `distribution_test.py` with an independent original-policy catalog fixture and simulated public downloads. Verify stable and pinned 0.4.3 install/update, reinstall, upgrade from the installed release, repeat, rollback, active CLI and skill links, and no eager pulls. Reject altered policy/catalog combinations before dispatch even with recalculated checksums; preserve the active version on failure or prior damage (V9).
- [ ] 3.4 Verify installed init and suite selection for adjacent patches after update, including exact `magento`, revision and verified image references. Preserve installed reader tamper checks. Update `docs/installation-global.md` and check its revision, reader rollout and recovery examples against the two catalog generations (V4, V9).

## 4. Fixture evidence and integration checks

- [ ] 4.1 Update `tests/live/matrix_cell.py` to require policy 2/2 while retaining exact fixture, profile and runner checks. Extend `matrix_test.py` to reject a different accepted patch for the same base in fixture validation and evidence. Verify the installed release-pair exception still rejects `2.4.9-p1` and ordinary selection uses `php85` (V10).
- [ ] 4.2 Run the focused samples in `design.md` before broad checks, using a commit with matching policy for the HEAD-based plan. Check `matrix_report_test.py` and `docs/wiki/Magento-Matrix.md` against exact fixture identities and outcome fields. Preserve all nine native selections and historical evidence (V10).
- [ ] 4.3 Confirm the issue checkout, isolated fixtures and toolchain before broad runs. Run installer and site discovery (`python3 -B -m unittest discover -s tests/installer -p '*_test.py'` and the same with `tests/site`) and `tests/run.sh`. Record V1–V10 results, cold/warm operations, remaining assumptions and unexecuted live checks. Keep synthetic, actual suite and release evidence distinct.

## Workflow follow-up

- After verification and archive, check the synchronized specs and changelog. Reconfirm required local checks on the final clean commit. Track hosted `test`, the nine native checks and `Magento compatibility` separately for that revision.
