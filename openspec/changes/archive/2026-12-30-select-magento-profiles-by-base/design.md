# Design

## Context

At `bbb322105900cb0480b5aab035828d6e147677a6` (published `v0.4.3`), `project.py:initialize` and `project_images.py:resolve_and_prepare` both call `compatibility.resolve_root`. It already reconciles exact evidence, then looks up the full pin in `matrix()`. The three fixture pins are also the only keys. `scripts/package_release.py` consumes the values for its image plan, `scripts/distribution.py` independently verifies the policy, and `tests/live/matrix_cell.py` requires `(schema, revision) == (1, 1)`.

## Goals / Non-Goals

**Goals:** One offline selection rule across source and installed commands, explicit release verification and independently checkable fixture evidence.

**Non-Goals:** Changes to discovery, constraint syntax, project configuration, service versions, image identities, platform checks, release authorization, CI job count or historical results. No rollout or publication as part of this change.

## Decisions

1. **Separate coverage from evidence.** Replace `versions` with one canonical plain `base` string per row. Increment policy `schema` and `revision` to 2 per `compatibility.md`: this changes both the file format and its meaning. Reinterpreting old lists would silently broaden old policies; deriving coverage from `fixture` would make a fixture edit change support. Validate the entire document, including exact integer identifiers, unique keys, IDs and bases, variant kinds, and a fully valid fixture whose base equals the row's. Reject obsolete or mixed shapes. Keep `matrix()` values usable by the existing image plan.
2. **Look up only after reconciliation.** Retain whole-input version validation, existing bounds on metadata, product/source agreement and patch-sensitive constraint checks. Extract the complete validated triple for one dictionary lookup. Build a fresh result with `magento` set to the original pin. Prefix matches could admit `2.4.80`; stripping suffixes earlier would hide conflicts. No enumerated patch list, per-command resolver, cached project decision or extra I/O. Keep errors short and free of project content; point `unsupported_version` to the supported bases.
3. **Verify policies by release identity.** Keep the producer (`image_plan`, `archive`, `scripts/release-images.py`) strict about the current policy and nine image IDs. In the standalone verifier choose the expected policy and catalog `matrix_revision` from the verified release version and full commit, independently of archive claims. Only the exact `0.4.3` pair above uses policy 1/1 and matrix revision 1. New packages use 2/2 and matrix revision 2. Retain catalog schema 2, approval and distribution schema 1, and exact comparisons including types, fixture pins, variants and digests. Regenerate both shells with `scripts/render-bootstrap.py`. Do not import downloaded code during verification.

   `PREVIOUS_RELEASES` selects a smaller inventory and eager pulls in `scripts/smoke-public.py`; adding 0.4.3 there would break its full catalog. Keep those earlier releases unchanged. Preserve `scripts/install.py` checks of the previous installation, atomic switching, and `image_catalog.py` verification through each package's own verifier. A permissive fallback based on the incoming schema would allow downgrade of a new package.
4. **Keep execution and evidence exact.** Change the native fixture policy expectation to 2/2. Retain the exact comparison against `ROWS`, fixture revision, observed runtime, `matrix_gate.py` evidence fields and public report checks. Preserve the installed GraphQL release proof's exact `2.4.9` restriction and PHP 8.4 pair; ordinary `2.4.9` and `2.4.9-pN` use PHP 8.5. A shared profile cannot establish suite success.

## Risks / Trade-offs

- Service needs can differ within a base → keep runtime, lock and platform verification, including `runner/bin/m2t-verify-suite.php` exact identity. Explain selection limits and report only exercised patches (P03/P07).
- Stale state on a branch change → re-read the selected root each time. Retain input fingerprints, independent mutable generations and image checks. Compare cold/warm acquisition counts with the same suite inputs; no new services, warnings on success or background work (P01/P02/P05/P08).
- Damaged packages or incomplete preparation → fail before activation or project publication, preserve the previous installation and verified progress, and keep recovery guidance bounded. Use isolated test homes and synthetic data (P04/P06/P09/P10/P11).

## Migration Plan

Ship regenerated readers before the first revision-2 package. Until then, the new scripts must still verify and install the current stable `v0.4.3`. A verified update to a revision-2 package enables base matching without migrating `.m2t` or rewriting Composer metadata. An explicit rollback to the original release restores its exact-only resolver. Preserve existing project files, caches and other installations on failure.

## Verification and preflight

All execution evidence is pending. AC numbers follow #254 in order. Run focused samples first; use the issue checkout, disposable HOME/XDG and temporary repositories. The CLI fixture's `init_images` writes a `2.4.8-p5` source pin, so set the desired product evidence **after** setup. Avoid suite stubs that replace selection itself.

| Issue | Boundary and fixture assumption | Proving check |
| --- | --- | --- |
| AC1, AC7 · V2–V3 | `compatibility.py` currently indexes only fixture pins | Extend `tests/installer/compatibility_test.py` across the issue table, `2.4.9-p123`, source, exact requirement and CE/EE locks. Check complete results, service IDs and offline immutability. |
| AC2, AC7 · V1 | `project.py` selects before publication; the current init fixture uses a nested root | Extend `tests/cli/init.bats` with a single `src` application, matching `2.4.8-p4` pins, stock suite inputs and image stubs. Cover clean human/JSON, inferred/explicit and warm retry; compare file bytes and operations. |
| AC2–3 · V4 | `image.sh` sends `unit`, `integration`, `graphql` to `project_images.py` | Exercise initialized suite commands with real selection and stubbed infrastructure across `2.4.8-p4` → `2.4.8-p6` → `2.4.7-p9`. Check exact identity, fingerprints, roles and reuse alongside repeated init. Extend `tests/installer/distribution_test.py` installed selection and `tests/runner/unit.bats` mismatch coverage. |
| AC1–3 · V5–V7 | Current offline negatives include valid patches; `tests/cli/unit.bats` checks old advice | Replace obsolete negatives with unlisted bases. Check malformed locks, range-only ambiguity, exact conflicts and satisfying/excluding ranges offline. Check init exit 78, no acquisition/writes, concise guidance and private unit log. |
| AC4 · V8 | Policy validation and `package_release.py` read tagged bytes | Extend policy and `tests/installer/package_test.py` corruption cases: overlap with different fixtures, invalid bases, out-of-base fixtures, bad variants, mixed shapes and revisions. Require `invalid_matrix` and no output archive. |
| AC5 · V9 | Package parity currently rejects `2.4.7-p9` | Extend isolated checkout/unpacked comparisons for all three neighboring pins, malformed and unsupported inputs. Check `bootstrap_test.py` generated bytes, installed reads and `distribution_test.py` install/update with simulated downloads. |
| AC5 · V9 release continuity | Original catalog and installed inventory differ from pre-catalog releases | Use a frozen 0.4.3 policy/catalog in the existing release stub, independent of the current producer. Exercise stable and exact downloads, reinstall, upgrade from an active old install, repeat and rollback. Repack tampering with refreshed checksums; reject crossed revisions, wrong coordinates and altered rows before dispatch. Check damaged active files block switching. |
| AC6–7 · V10 | Native fixture and report consumers require exact rows | Run `tests/installer/matrix_test.py` and `tests/site/matrix_report_test.py`; reject a different accepted patch in fixture/evidence and release-pair checks. Review CLI help, packaged guide, README, quick start, installation and Wiki examples against observed results. |

`CONTRIBUTING.md` and `.github/workflows/runner-image.yml` define broader checks. No root dependency lock applies; Composer locks belong to test fixtures. Confirm tools, fixture inputs, Linux amd64 isolation and the issue checkout mounted read-only at `/code` before expensive runs. `matrix_test.py` invokes `scripts/package_release.py` against **HEAD**: run that check after committing the matching policy. Record exact-candidate local and hosted results separately, including any unexecuted live checks.
