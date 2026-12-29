# Design

## Context

`scripts/release_artifacts.py:read` couples `binary=True` to an octet-stream request. Both downloads need a stream, but only [Release assets](https://docs.github.com/en/rest/releases/assets#get-a-release-asset) use that header. The [Actions ZIP API](https://docs.github.com/en/rest/actions/artifacts#download-an-artifact) redirects to temporary storage.

## Goals / Non-Goals

Fix all callers of `recover` at the shared download boundary. Keep the build record, verification order and authorization model intact. No new HTTP client, retry on 415 or changes to public downloads.

## Decisions

- Let the caller select `Accept` independently of streaming. In `recover`, request `application/vnd.github+json` from Actions and retain the binary stream, temporary file and response context manager. Turning off binary mode would parse the ZIP as JSON. Preserve the octet-stream default for `release_delivery.assets` and ordinary JSON handling for `metadata`, `release_gate` and `release_delivery.discover`.
- Keep the unredirected bearer header. Exercise actual redirect handling with a synthetic transport below the reader, restricted to fake responses for the expected API and storage requests. `ReleaseScenario` blocks opener calls and `DeliveryTest` replaces `delivery.read`; isolate transport tests from these patches while blocking unexpected I/O. Keep the existing higher-level tests.

## Risks / Trade-offs

- A simulated redirect could hide a token leak. Inspect the actual second request and keep tokens, signed URLs, keys, fixture details and raw logs out of diagnostics.
- A mocked recovery could hide changed IDs on retry. Check stage-specific roles and IDs against the sealed build and exercise real recovery separately. Simulations cannot establish public availability.

## Evidence matrix

All rows are pending in `tests/installer/image_publication_test.py`.

| ID | Boundary | Proving check |
| --- | --- | --- |
| A | `recover` for both original IDs | Reject octet-stream with 415; otherwise 302 to a synthetic ZIP. Check first request, bounded reads, closure and distinct exact `.gpg` bytes. |
| B | `read` across origins | Observe dummy bearer on API only, including redirected asset reads. Check safe output. |
| C | Metadata and `release_delivery.assets` | Parse JSON, reject unexpected next pages and allow explicit pagination. Require octet-stream for 200 and 302; reuse equal bytes and reject conflicting bytes even with matching metadata before further writes. |
| D | `validate_build`, `recover`, `release-images.py` | Retain `ArtifactTest` identity/expiry and package/OCI checks. Cover missing or substituted IDs, transfer failure, truncation, wrong digest and invalid member or ciphertext. Keep outer checks valid when testing inner checks; stop before affected use or writes. |
| E | `release_workflow.run` | Extend `DeliveryTest.test_retry_from_immutable_images_requires_fresh_consumer`: producer 1, later authorized retry, both roles in publish and original package in consumer and complete. Require fresh proof, preserve guards and avoid rebuilds and duplicate writes. |
