# Proposal

## Why

In [#130](https://github.com/rocker-code/m2t/issues/130), routine releases stall at a deliberately failed job and require private evidence handling, a variable edit and manual publication. Sharing one environment across four jobs would interrupt preparation and repeat approval.

## What Changes

- Reserve upstream branch and tag creation, release initiation, retries and approval to current repository admins. Keep fork PR checks read-only. Block activation until the owner resolves independent `Contents: write` access to Releases on existing tags.
- Automate candidate qualification against independently approved evidence. Route unresolved risks to private review.
- **BREAKING** for operators: retire `M2T_COMPOSITION_REVIEW` as authorization. Require explicit combined-policy adoption and one protected approval for the exact candidate and attempt.
- Deliver and verify corresponding sources in this repository before immutable images. Complete the two-asset GitHub Release after installed consumer proof, preserving notes and preventing channel rollback.
- Document setup and recovery and rehearse on hosted Actions with simulated writes.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `global-distribution`: qualify and authorize exact releases, verify source access, automate delivery and safely resume partial publication.

## Impact

Changes affect `runner-image.yml`, release tooling, installer tests and operator documentation. Keep installer v1, Minimum, consumer search assertions and ordinary validation intact. Exclude #99/#100, public availability claims, deployment, live configuration, tag changes and real publication, including pending `v0.3.0`.
