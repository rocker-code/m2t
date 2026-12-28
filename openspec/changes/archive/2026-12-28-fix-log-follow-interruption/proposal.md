# Proposal

## Why

All three attempts of [the RC2 run](https://github.com/rocker-code/m2t/actions/runs/52218774795) failed the `m2t logs` follow test after SIGINT, without reporting the actual exit status. A local reproduction shows how an interrupt during file revalidation can turn Ctrl+C into a false access error; the hosted cause remains unconfirmed.

## What Changes

- Preserve the reader's required exit status 130 and quiet termination when interrupted immediately after forwarding appended bytes.
- Exercise that interruption deterministically and report the numeric status on failure in the existing real CLI test. Keep the live producer writing independently.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `execution-log-reader`: Clarify that Ctrl+C during post-write revalidation exits 130 without a spurious diagnostic or further output.

## Impact

Limited to `skills/m2t-integration-tests/scripts/lib/logs.py` and the `tests/cli/logs.bats` follow fixture. This RC3 prerequisite for #94 leaves finite reads, private file checks, producer lifecycle, runner, OpenSearch and release automation unchanged. No tag, publication or #94 implementation is part of this change.
