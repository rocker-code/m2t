# Design

## Context

At RC3 (`b7f05abbba75b7329b0b43632ed7c6b5fabe1b0b`), `.github/workflows/runner-image.yml` calls `promote` after `prove-consumer`. The command verifies the candidate, handles aliases and returns the inputs for `handoff`. Skipping the job would lose the operator files.

## Goals / Non-Goals

Separate alias eligibility from release verification. Keep immutable publication, Minimum proof, workflow permissions and GitHub Release selection unchanged.

## Decisions

In `scripts/release-images.py:promote`, use the stable flag from `version_key()` after the existing checks. Give both alias loops an empty list for prereleases. This covers every accepted suffix, preserves stable ordering and keeps a single path from verified bytes to the approval record.

## Risks / Trade-offs

An early return could bypass a check; a write-only guard could still block a valid prerelease on alias lookup. Exercise the real promotion and handoff with `ImagePublicationTest.candidate()` and simulated registry operations in `tests/installer/image_publication_test.py`.

| ID | Behavior | Proof pending in Apply |
| --- | --- | --- |
| P | Verified prerelease | RC3 with absent `:0.3` and `:latest` at `0.2.2`, plus a non-RC suffix: resolve only version and SHA, check labels, write no aliases, verify exact archive bytes and approval with `approved_pair`, exclude private evidence. |
| V | Failed verification | Extend receipt, scan, review and changed-package cases to prereleases; reject either immutable tag mismatch and conflicting runner or Minimum labels. No handoff or registry writes. |
| S | Stable promotion | Simulate creation and advancement to the proved digest, readback and no-op retry. Move the older-retry fixture to stable versions; a newer or equal-version conflicting second alias must block both writes. |
