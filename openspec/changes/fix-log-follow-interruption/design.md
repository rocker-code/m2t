# Design

## Context

At RC2 (`9ee78d7f6620a9afaae422e552c80deaff389ec0`), `stream()` revalidates the path after writing to stdout. In `directory()`, SIGINT after closing the parent but before assigning the child leaves `finally` closing the same descriptor again. The resulting `OSError` masks `KeyboardInterrupt` and maps to exit 1. The prior reproduction used a different test image and serves only as background. See [proposal](proposal.md).

## Goals / Non-Goals

Keep interruption independent of Python cleanup. Preserve directory ownership and permission checks, no-follow traversal, the pinned log descriptor and genuine read errors. No producer signals, state writes, production test hooks or timing changes.

## Decisions

- Transfer responsibility for final closure to the child before closing the previous descriptor. Suppressing close errors would hide genuine failures. Reordering alone addresses the reproduced gap but still relies on an asynchronous exception surviving cleanup.
- In the dedicated follow process, install a SIGINT handler before announcing readiness that exits directly with `os._exit(130)`. This avoids unwinding through Python finalizers or waiting for a loop flag during blocked output. Keep finite reads and the normal error path intact.
- Exercise the real `logs.py` entry point in an isolated fixture subprocess. After a successful stdout write of appended bytes, have a one-shot test wrapper perform the next real directory close and immediately signal only that reader before returning. Require the trigger to fire. Use observable events and bounded waits, independent of line numbers, sleeps or retries. Keep the separate uninstrumented CLI cases.

## Risks / Trade-offs

- Direct exit skips Python cleanup and buffered flushes → restrict it to follow. `cli.sh` uses `exec` before lifecycle setup, identification is flushed, `stream()` writes bytes directly and the OS releases reader descriptors. Revisit if the reader gains cleanup obligations.
- Hosted timing may expose another failure → include the actual numeric return code and a fixed case label on assertion failure, without dumping logs, paths or raw stderr.

## Verification

Use the implementation checkout mounted at `/code:ro` and isolated Bats state from `tests/cli/helpers.bash`. Record the actual mount, test image ID, Python and Bats versions and fresh evidence for both runs. Use the same verified image ID and regression for red and green. All proofs are pending.

| ID | Boundary | Proof |
| --- | --- | --- |
| T1 | Descriptor handoff and SIGINT | New deterministic case fails on the unchanged RC2 reader for the reproduced wrong exit, then passes with 130, exact bytes and no extra diagnostic. |
| T2 | Producer isolation | `tests/cli/logs_follow.py`: real CLI receives SIGINT after append for empty, zero-tail and populated inputs; reader exits 130, producer writes again and exits zero. |
| T3 | Private, finite and failed reads | Run all `tests/cli/logs.bats`, retaining unsafe-target rejection, bounded output, and exit 1 with a single diagnostic on target loss, replacement, denial or truncation. |
