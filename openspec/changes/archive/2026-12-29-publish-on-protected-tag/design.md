# Design

## Context

At `7b7212c`, `runner-image.yml` and `release_workflow.py` bind every delivery stage to `combined-v1`, policy reads, a vote and source publication. `release-images.py` already prepares and checks the pair; `release_delivery.py` protects drafts, asset bytes and channels. `distribution.py`'s schema-1 approval record contains identities and a checksum, with no reviewer field. Keep that interface and the separate public smoke requirements.

## Goals / Non-Goals

**Goals:** Isolate untrusted validation, preserve exact bytes across jobs and retries, and distinguish successful writes from public availability.

**Non-Goals:** New installer formats, recipe changes, changes to PR/main scans or independent public smoke claims. No live rehearsal, activation or settings changes here.

## Decisions

1. **Use the protected push as authority.** Retain `test` and serialized delivery. Require a distinct one-time `M2T_RELEASE_MODE=tag-v1` and explicit upstream protected tag creation guards at entry to release jobs. Use a read-only preflight after `test` for strict existing version parsing, event flags (created, never deleted/forced), repository, ref, workflow SHA/ref, checkout and live tag resolution including annotated tags. Keep the `v0.3.0` exclusion. Fail closed on missing proof. Repeat the live target and context checks before each write using job-scoped repository access. A `v*` filter alone cannot establish these facts. Remove actor, environment and ruleset API audits from runtime; setup owns those restrictions.
2. **Use the build record as the sole candidate.** Collapse qualification into integrity validation of the package and both OCI layouts. Preserve tool integrity pins independently of the old policy where needed. Move shared serialization, time and fingerprint helpers out of `release_qualification.py`. Bind repository, run, producer attempt, tagged revision, workflow, fixture fingerprint, pair, artifact IDs, hashes and expiration. Retain automated role-separated encryption for package and images to avoid exposing unpublished payloads; limit keys to consumers of each role. Remove source, diagnostics and private proof uploads. Keep raw logs and fixture data in disposable private storage with cleanup on failure. Emit only safe stage results, public identities and opaque proof digests.
3. **Separate writers and proof.** Revalidate recovered bytes before publishing. Check all immutable coordinates before the first copy. Reuse Minimum only on matching recipe tree, upstream checksum, labels, OCI graph and attestation subjects; preserve runner version and short SHA bindings. Give package write only to image and alias jobs and contents write only to Release completion. Keep fixture access and Composer credentials in the read-only consumer. Bind its sanitized receipt to candidate digest, current attempt, fixture, installed search observations and live image. Require it for completion and promotion. A single privileged build-and-install job would expose writes to fixture execution.
4. **Recover by comparison.** An admin reruns the original protected event, retaining the verified build when resuming after writes. Resume from the consumer for fresh proof even if a later job failed; reject stale proof, substituted artifacts or missing originals. Keep existing draft discovery, notes, asset comparisons, channel checks and guarded writes. Freeze all stable channels if any is newer. Finish with a clean anonymous job using the exact-version installer, checking both downloaded assets and both pulls against the candidate. Authenticated readback alone misses private packages. Failure leaves writes intact for verified retry. The separate two-version pipe smoke remains outstanding.

## Risks / Trade-offs

- Rules can drift; a protected flag cannot prove who may bypass creation. Review all effective grants during setup and after permission changes. Tag only trusted revisions, including their workflow code. An authorized retry derives authority from the original event; restrict rerun access operationally.
- Expired artifacts or conflicting remote state can prevent automated repair. Stop and escalate without replacing immutable material. Recheck before each write and verify remote results; serialization cannot exclude independent writers.
- Deferral leaves real obligations with maintainers. Before tagging, identify applicable terms, include notices and arrange any required corresponding sources, patches, instructions or offers and retention. Withhold the tag if unresolved.

## Migration Plan

Document future operator actions only. Keep the protected approval environment intact. Check active upstream branch creation `30749646`, tag creation `30649001` (all names, admin-only bypass), version immutability `30648951`, independent publication grants and fork restrictions. Verify public GHCR visibility and repository access, protected tag-only secret scopes, package/image transport keys, fixture pin and read credentials. Rehearse with simulated writes. Only after reviewed code and setup, deliberately switch to `tag-v1` for future tags. Missing or legacy mode disables this path; the old workflow requires `combined-v1` and its approval. To pause, disable the new mode, stop pending delivery and reconcile partial writes before resumption. Never weaken the legacy environment or retag for recovery.

## Evidence matrix

All proof pending Apply. Extend `tests/installer/image_publication_test.py` with fake GitHub, registry and workflow inputs unless indicated. Replace approval, baseline and source-only assertions superseded by #132; retain privacy, graph, installer and recovery coverage.

| ID | Boundary and former assumption | Focused proof |
| --- | --- | --- |
| A | `release_artifacts.py`, `release_workflow.py`, `release-evidence.sh` formerly require qualification and votes | Run a stable fixture through delivery without obsolete inputs; verify package, attestations, Minimum reuse, restricted outputs and sanitized failures. Exercise anonymous success and denied download/pull via `distribution_test.py` and publication fixtures; keep `package_test.py` license checks. |
| B | `release_delivery.py` must preserve drafts and monotonic channels | Extend `DeliveryTest` for exact two assets, notes, prerelease isolation, newer channels, interrupted draft/alias, duplicate or conflicting bytes and repeat. |
| C | `release_gate.py` previously queried policy; workflow relied on legacy mode | Replace authority fixtures with event and mode rejection, failed test/build, moved tag between writes, altered/expired candidate, conflicting image and invalid subject; assert no further writes. Check guide against setup and simulated migration. |
| D | Consumer receipt formerly included approval and uploaded private proof | Extend `ConsumerSearchTest` and delivery fixtures: fail after image writes, reject wrong fixture/digest or stale receipt, reuse original images, repeat installed GraphQL proof, complete once. |
| E | `runner-image.yml` and rehearsal must isolate fork code | Inspect real job conditions, dependencies, permissions, checkout and secret use; simulate fork branch/tag, upstream PR, main merge and dispatch. Pair with supervisor ruleset inspection; fixtures alone cannot prove GitHub settings. |
