# Tasks

## 1. Private fixture checkout

- [x] 1.1 Extend `tests/installer/image_publication_test.py` to execute the actual checkout step in isolation with a temporary Git repository, file transport only and dummy credentials. Confirm the old workflow fails the access check. Assert a clean detached pin, `0755` project and nested directories, `0644` configuration, retained executable bits, `0700` parent and `.git`, unchanged external symlink target, silent output and no stored authentication.
- [x] 1.2 Update `prove-consumer` as designed and assert the exact `release-fixture/project` smoke argument, receipt ordering and unconditional cleanup. Run `python3 -B -m unittest discover -s tests/installer -p 'image_publication_test.py'` and confirm the checkout, permissions and failed-proof gates pass.
- [x] 1.3 Run `python3 -B -m unittest discover -s tests/installer -p '*_test.py'` to verify the simulated release flow, including recovery and promotion.

## Workflow follow-up

- Record the fix in the `0.4.2` changelog, preserving the existing English documentation entry and distinguishing incomplete `0.4.1` publication.
- The coordinator verifies the candidate checkout with the isolated non-root runner (recheck exits 0, project read-only, Git metadata inaccessible), then checks CI and the authorized new tag through consumer proof, completion, promotion and anonymous readback.
