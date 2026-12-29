# Tasks

## 1. Reproduce and correct negotiation

- [ ] 1.1 Add the offline A–B regression in `tests/installer/image_publication_test.py` below the real reader. Before changing production code, verify `scripts/` matches `v0.4.0` (`f9a46ca55d02c1ffd22b851cc34e0e9d89c6d323`) and record the failure specifically at HTTP 415 for the Actions request.
- [ ] 1.2 Separate request media type from stream handling in `scripts/release_artifacts.py`. Run the same regression unchanged and confirm A–B pass on the first request for both roles, including redirect isolation, bounded reads and closure.
- [ ] 1.3 Exercise C through the real reader and Release asset comparison. Verify JSON and pagination safeguards, direct and redirected binary readback, reuse and conflict rejection. Check upload headers and public installer behavior remain unchanged.

## 2. Verify integrity and recovery

- [ ] 2.1 Extend existing tests for D. Preserve build fingerprint, run, revision, producer attempt, role/name, expiry, unique IDs, ZIP length and digest, single member name/size, ciphertext hash, package checksum and OCI identity checks. Verify invalid inputs block affected consumption and writes.
- [ ] 2.2 Extend the retry simulation for E and assert original IDs per stage, fresh proof and only missing authorized writes. Run `python3 -B -m unittest discover -s tests/installer -p 'image_publication_test.py'` and record A–E results.
- [ ] 2.3 Confirm installer discovery, Python, Git, GnuPG and isolated synthetic fixtures in this checkout. Run `python3 -B -m unittest discover -s tests/installer -p '*_test.py'` and record the full result.

## Workflow follow-up

- Repeat the full installer suite on the final clean commit after archive and changelog. Include the before/after regression, focused and full results and required hosted `test` check for the PR head in Validation. Keep all evidence sanitized and distinguish simulations from live publication.
