# Tasks

## 1. Protected creation and validation

- [x] 1.1 Replace runtime policy and vote checks in `release_gate.py` with tag and revision verification. Exercise C including missing/legacy mode, invalid events, annotated tags and mid-delivery target drift.
- [x] 1.2 Rewire `runner-image.yml` around successful read-only `test`, preflight and least-privilege jobs. Prove C/E against workflow guards, dependencies, secret use and checkout settings; simulate a fork through main merge and a failed build.
- [x] 1.3 Document the all-name rules, bypass and independent access checks, fork requirement, minimum setup and deliberate migration in `docs/installation-global.md`. Compare with the three inspected rulesets and test that changing legacy settings alone cannot activate publication.

## 2. Candidate integrity and privacy

- [x] 2.1 Simplify `release_artifacts.py`, `release_workflow.py` and `release-evidence.sh` to retain the bound package and image build record. Exercise A/C tampering, expiry, run and role isolation, package checksums, OCI subjects, recipe reuse and conflicts before writes.
- [x] 2.2 Retire release qualification, source writes, approval rehearsal dependencies and obsolete policy, summary and retry fields across scripts and workflows. Replace obsolete tests with A/C simulated success and sanitized failure checks; confirm PR/main scans remain unchanged.
- [x] 2.3 Update setup and recovery guidance for retained secrets, license files, deferred analysis and actual third-party obligations. Check package notices and verify documentation and summaries make no scan or clearance claims.

## 3. Delivery and recovery

- [x] 3.1 Wire `release-images.py` publication to the verified record and bind read-only installed Magento search proof to the current attempt. Exercise D with a failed proof, stale receipt, matching retry and immutable conflict.
- [x] 3.2 Adapt `release_delivery.py` and completion/promotion guards to the new proof. Exercise B/D for draft notes, exact assets, prereleases, missing writes, conflicting bytes and older stable retries without rollback.
- [x] 3.3 Add isolated anonymous exact-version verification after publication and document safe retry starting points. Exercise A/B with simulated public installer downloads and pulls, including denied access, without claiming real public smoke evidence.

## 4. Integration verification

- [x] 4.1 Run the focused A–E samples before full installer discovery, then check the affected workflow and repository-required suites after environment preflight. Record results and pending hosted checks separately; use only simulated release writes.
- [x] 4.2 Reconcile evidence with the delta and run `openspec validate publish-on-protected-tag --type change --strict`; verify the resulting change before archive.
