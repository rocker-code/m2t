# Proposal

## Why

Both consumer attempts in the [v0.4.1 release run](https://github.com/rocker-code/m2t/actions/runs/52457573408) exited 78 after image publication. A synthetic checkout reproduced that exit when the non-root runner could not read the fixture configuration during the GraphQL input recheck.

## What Changes

- Give the runner read-only access to the pinned project while keeping the fixture private on the host and protecting Git metadata and credentials.
- Exercise the workflow checkout offline and verify the exact project passed to the installed consumer smoke.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `global-distribution`: Specify fixture access and privacy during installed consumer verification.

## Impact

Limit the fix to `prove-consumer` in `.github/workflows/runner-image.yml` and `tests/installer/image_publication_test.py`. Deliver through a new `v0.4.2` tag under the existing release process. Preserve previous tags, images, release gates and runtime behavior. No new dependencies.
