# Tasks

## 1. Local policy and safe reporting

- [x] 1.1 Add the Python helper under `scripts/` and `tests/installer/trivy_ci_test.py`. Prove report identity, valid empty forms, malformed input rejection, independent failure for vulnerabilities, secrets and misconfigurations, and success with license warnings alone (matrix 2, 6).
- [x] 1.2 Add `.trivyignore.yaml` with an empty mapping and strict local validation and matching. Prove exact scope, invalid entries including licenses and UTC expiry with synthetic inputs and a fixed clock; confirm matches against sanitized Trivy 0.70.0 output for all categories, including package and file licenses (3–5).
- [x] 1.3 Render the bounded English summary before returning the aggregate result. Test full license counts even with applied exceptions, separate applied IDs and dates, unresolved totals, safe remediation and operational failures; check both streams and summary for leaks (2, 3, 6).
- [x] 1.4 Document the `test` check, blocking categories, advisory licenses and exception review process in `docs/wiki/Imagem-do-runner.md`. Validate a sanitized example with the same parser and confirm no actual exception is committed (1, 3–5).

## 2. Candidate scans and workflow integration

- [x] 2.1 Collect all three scans with the pinned container and private temporary storage. Exercise scanner arguments, alternate suppression prevention, missing images, scanner errors, continuation, cleanup and failure propagation with stubbed Docker (1, 4, 6).
- [x] 2.2 Wire collection into `runner-image.yml` and provision the safe YAML reader for CI and tests. Extend `image_publication_test.py` and review the workflow against the base to verify event guards, existing test steps, read-only access, no uploads or rebuilds and unchanged tag controls (1, 7).
- [x] 2.3 Run focused policy and publication tests before `python3 -B -m unittest discover -s tests/installer -p '*_test.py'`. Validate workflow syntax and exercise the integrated helper with the existing local images. Record sanitized results and any unresolved findings without granting exceptions.

Local exercise (2026-12-27, Trivy 0.70.0): all three scans completed. The checkout had 4 misconfigurations and 30 license warnings. Existing runner and search images had 2,651 and 140 vulnerabilities and 1,247 and 793 license warnings, respectively. No secrets or exceptions. The helper returned 1 for unresolved findings. These counts describe local inputs only.

## Workflow follow-up

- Preserve required final local checks. Record authorized fork PR and `main` run evidence separately when available (1); local simulations cannot certify hosted execution.
