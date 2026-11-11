# Implementation evidence — issue 24

## Pinned contract and source

Issue #24, approved planning commit `c659971e77198edea9c22ea026917eb6976236f1`, base
`1a8155e1113c78e2e2e33148e764f339d6c580be`. No #25 implementation consumed.
Rancho standalone disposable clones A (clean) and B (one deliberate uncommitted test
marker) both at `7c19aee5d070b374263045498e09567ef59d380d`.

## Requirement → implementation → executable proof

| Contract scenario | Code | Proof |
| --- | --- | --- |
| Default XML, explicit worktree/config, unchanged PHPUnit argv, invalid paths | `cmd_unit.sh`, `m2t-unit`, `cli.sh` | `tests/cli/unit.bats`, `tests/runner/unit.bats`; real Rancho PagBank class and filtered run |
| Disposable current code and no services/source writes | `cmd_unit.sh` one `--network none` container, `m2t-sync` unit scope | Real clones A/B, B's visible uncommitted marker, `tests/live/unit.sh` Git index/modes/inventory check; nested read-only volume write rejection |
| Compatible vendor/cache/credential boundary | existing `vendor.sh` key/locks/builder, unit-only hit reporting | `tests/cli/vendor.bats`; final key `637b2d037f1a33b8` on pinned image, subsequent hit without auth; no auth path/env passed to final container |
| Native output, failure status, JUnit opt-in, empty/skipped-only | `m2t-unit` private JUnit testcase receipt, `cmd_unit.sh` report export | `tests/runner/unit.bats`, `tests/cli/unit.bats`; Rancho empty filter exits 64, real optional JUnit 1 testcase; non-TTY delayed output before failure |
| Existing integration/GraphQL behavior | new dispatch and unit-only snapshot scope, no Compose changes | Full `tests/run.sh`, image smoke, ShellCheck; no existing test or CI job removed |

The final image `m2t-runner:issue24-final2` has ID
`sha256:daa6102342acccebb63a067b6a25c93af71b2ea9cba321fafd9ebcc70c8dac2b`.
Its `/m2t/bin/m2t-unit` and `/m2t/bin/m2t-sync` SHA-256 hashes match the
feature checkout's `runner/bin/` sources byte-for-byte.
Final-image vendor Composer preparation was ~239.2s (shared Composer download cache may have
been warm). First real class on an earlier candidate image executed 5 tests/17
assertions, passing in PHPUnit ~0.5s after snapshot ~3.8s; this is not a comparable
speedup measurement. The pinned-image B clone, filtered to
`testHandlesSuccessfulResponseWithoutLoggingPayload`, printed its uncommitted marker
and passed 1 test/2 assertions; JUnit exported. A clone on the same pinned image
reused vendor and passed 1 test/5 assertions; source/index metadata and owned
container inventory remained unchanged. Empty filter on B produced PHPUnit's
`No tests executed!` then m2t status 64. No integration services were started.
Concurrent filtered runs on A and B passed independently (A: 1/5, B: 1/2,
including B's marker), with separate invocation containers. A newly untracked
`Issue24UntrackedTest.php` in B also ran (1/1) alongside a mode-600 synthetic
`src/app/etc/env.php` containing a sentinel; no sentinel was copied or printed.
The clones were not modified by m2t; deliberate B test/secret fixture edits
remain confined to that disposable clone until cleanup.
The complete PagBank class was repeated on the final pinned image after host changes:
5 tests/17 assertions passed; the warm vendor key was `637b2d037f1a33b8`.
`tests/live/unit.sh` independently confirmed unchanged Git status, index and
test-file ownership/mode/size/mtime around that exact run and no leftover unit
container. First cold builder used an earlier candidate image and its obsolete
vendor volume was removed after verifying no container used it; the pinned
image's compatible shared vendor cache is retained for future reuse. The earlier
`3e9e3dec8648b887` key and `7505656e…` image belong to a superseded candidate,
not the final-image pass.

Mount proof: a standalone container with anonymous writable `/app` and a nested
read-only vendor volume could create a file under `/app` but could not create one
under `/app/src/vendor`. `/src` remains read-only **and visible to executed code**;
this is not a general secrets sandbox. Runtime exclusions apply to `/app` only.

No official implementation verifier command is installed in this OpenSpec CLI
(only `validate`; `.opencode/commands/` has apply/archive but no verify). The
explicit scenario matrix above is the manual implementation verification.

Final candidate checks: focused unit Bats 8/8; `tests/image-smoke.sh
m2t-runner:issue24-final2` passed; ShellCheck `-S error` on changed shell
and library files passed (the host has no shellcheck binary, so this ran in
`koalaman/shellcheck:stable`); benchmark Python tests 18/18 passed;
`openspec validate magento-unit-tests-container --strict --no-interactive --json`
reported 1/1 valid, and `openspec validate --all --strict --no-interactive --json`
reported 13/13 valid. The final `tests/run.sh` ran in the reserved feature
checkout (image `m2t-test:dev` with this checkout bound read-only at `/code`):
TAP `1..241`, all `ok 1` through `ok 241`, no `not ok`; the exact running
container `4ce7b5f961d3` returned Docker wait status **0**. Full captured
stdout/stderr: `/tmp/opencode/issue24-full-bats-final.log`; terminal status:
`/tmp/opencode/issue24-full-bats-exit.txt`. Focused tests and the full suite
exercised the same final source files; no source edit followed the full run.

Performance-preservation review: no existing CI job, test discovery, exclusion,
assertion or threshold was removed or weakened. Unit execution is an additive
command; the small focused Bats cases run under the existing full test job.
Cold/hit observations above are not a controlled before/after benchmark;
throughput benefit remains unverified. Rollback is to stop invoking `unit`;
existing integration and GraphQL runners remain unchanged.
