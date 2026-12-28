# Proposal

## Why

An offline replay of `0.3.0-rc.3` created `:0.3` and moved `:latest` from stable `0.2.2`. The [RC3 workflow](https://github.com/rocker-code/m2t/actions/runs/52293905625) stopped at operator review before promotion, giving us time to protect both channels for RC4.

## What Changes

- Reserve runner `:<major>.<minor>` and `:latest` for stable promotions. Prereleases skip all access to both aliases.
- Keep the same verification and two-file operator handoff for every release. Document how operators select a prerelease explicitly.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `global-distribution`: Define when a verified release may move runner aliases.

## Impact

Limit changes to `scripts/release-images.py`, installer publication tests and operator guides. Preserve the workflow, OpenSearch Minimum, immutable publication and installer selection. This prerequisite for #94 excludes consumer workflow work, approvals, tags and publication.
