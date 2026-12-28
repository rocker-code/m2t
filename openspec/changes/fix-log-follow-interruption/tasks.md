# Tasks

## 1. Reproduce the interruption

- [ ] 1.1 Add the bounded post-write SIGINT case from [T1](design.md#verification) to the isolated Bats follow fixtures. Keep the existing real CLI signals and deadlines in `tests/cli/logs_follow.py`; check failures report the case and actual numeric status without exposing private data.
- [ ] 1.2 Record fresh red evidence on this implementation checkout before editing `logs.py`. Verify the reader matches RC2, the real close triggered the signal after the append, and the test fails specifically on status 1 instead of 130. Record the mounted checkout, image ID and tool versions.

## 2. Preserve the interruption result

- [ ] 2.1 Correct descriptor ownership in `directory()` and handle SIGINT directly in the dedicated follow reader as designed. Record fresh green evidence for the identical T1 test on the same checkout and image ID: status 130, exact appended bytes and no additional diagnostic.
- [ ] 2.2 Run all `tests/cli/logs.bats` cases without skips. Verify T2 producer survival and T3 private access, finite output and genuine failure behavior. Record the evidence and strictly validate `fix-log-follow-interruption`.

## Workflow follow-up

- Preserve required local checks on the final clean candidate and separate hosted verification. Focused results alone cannot establish release readiness.
