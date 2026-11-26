# Exact-revision proposal review

## Scope and authority

- Issue: https://github.com/rocker-code/m2t/issues/45.
- Superseding operator-approved decision: https://github.com/rocker-code/m2t/issues/45#issuecomment-7151438322.
- Base: `62212189ad54db488c649ae0ada7fd2852ad475b`.
- Initial reviewed revision: `b2ab310939c0f435e5e731a581dc7341151b09fb8e7d9e9d02ecd14699a6350f`.
- Corrected revision submitted for verification: `282435aebf530f9b37b006f2b8e1fc59cf46ce83686e006c77abda0a2029fffa`.
- Exact file hashes and digest algorithm: `proposal-review-pin.json`. These are content pins, not commits or published artifact links.
- Independent reviewer: child session `ses_def5cb2f3ffex7bOZg6TVJ1nfd`, read-only, no checkout ownership.

## Initial result: CHANGES REQUIRED

The reviewer verified all eleven initial artifact hashes before and after review. The installed-state decision was accepted; no new feature was requested.

| Finding | Evidence | Correction |
| --- | --- | --- |
| P2: existing exec finalization scenarios still stop the container, conflicting with persistent process-only interruption | Main `container-php-execution/spec.md`, requirement `Interruption-safe exec finalization`; persistent change delta and design decisions 1/6 | Added a MODIFIED block for the existing requirement, distinguishing verified invocation helpers from persistent runners, preserving status/output and refusing ambiguous process cleanup |
| P2: identity rejects existing non-Git custom Composer layouts | `cmd_exec.sh:m2t_exec_project` supports explicit project/custom Composer directory; `environment.py` originally required root/src manifest | Optional validated Composer directory now flows through identity wrapper and coordinator; the selected project remains owner, while directory identity stays a vendor concern |

Tasks 1.1 and 1.2 were reopened during correction, revalidated and marked complete only after the targeted checks. Task 1.3 is foundation-level completion, not proof of routed commands, detached reconciliation or operational teardown.

## Correction evidence

- Docker Bats: `environment.bats`, `environment-lock.bats`, `worktree.bats`, `exec.bats`, `hooks.bats`: **53/53 passed**.
- New coverage includes a non-Git explicit custom Composer layout without root/src manifest, stable root ownership across selected package directories, rejection of missing/absolute/escaping selections without state creation, and directory forwarding under coordinator locks.
- `openspec validate persistent-agent-development-environment --strict`: passed after correction.
- `git diff --check`: passed.
- Existing runtime command routing remains unchanged. No shared MariaDB, persistent exec/unit, dependency-v2 routing or phase/lifecycle migration is claimed complete.

## Requirement → plan → proving evidence

| Boundary | Tasks | Proving evidence / obligation |
| --- | --- | --- |
| Stable private identity | 1.2 | `environment.bats`, including explicit non-Git custom Composer directory |
| Admission and independent execution | 1.3, 7.4 | `environment-lock.bats`; routed concurrency and detached-process checks remain pending |
| Shared durable DB and exact ownership | 2.1–2.3 | Provisioning crash/retry, foreign-name refusal, incompatible-image refusal, restart sentinel |
| Restricted runtime authority | 2.3–2.4, 6.5 | Cross-worktree/scope denial, wildcard-grant rejection, no persistent admin credentials |
| Immutable installed dependencies | 3.1–3.5 | Plugin installs once, path-content changes, interrupted publication, reset/GC contention |
| Current source and invocation authority | 4.1–4.4 | Source integrity, scratch isolation, authority noninheritance, process-only interruption |
| Phase receipts and hygiene | 5.1–5.6 | Input-class invalidation, failed-phase refusal, patch reset guidance, repeated mutations |
| Generated configuration | 5.2 | Relative paths/custom bootstrap, scoped connection settings, unchanged consumer files |
| Teardown and migration | 6.1–6.6, 7.5 | Read-only preview, consent, pending deletion retry, legacy transition, preserved Git/shared state |
| Complete warm loop | 7.1–7.6 | Exact-head gates and measured real Magento outcomes; publication remains a separate gate |

All rows after the foundational tests are planned obligations, not executed proof.

## Follow-up result

**READY FOR APPLY**, independently returned for corrected revision `282435aebf530f9b37b006f2b8e1fc59cf46ce83686e006c77abda0a2029fffa`.

The reviewer verified all eleven hashes and the aggregate before and after follow-up, confirmed both P2 findings resolved, and reported no remaining actionable proposal-level architecture findings. The base is unchanged and live main specs are untouched.

This approves the proposal for continued Apply, not the remaining implementation. The reviewer did not independently rerun the 53 Bats tests; those are author-run evidence. Installer tests were subsequently rerun by the author with bytecode writes disabled: 14/14 passed.

## Bounded SQL clarification — pending independent review

**PENDING REVIEW, NOT READY FOR APPLY** for the new exact revision in `proposal-review-pin.json`. The historical READY result above applies only to `282435aebf530f9b37b006f2b8e1fc59cf46ce83686e006c77abda0a2029fffa`, not this changed SQL boundary.

- Independent SQL reviewer `ses_dee27d160ffeatttGa1ScNo86q` returned **NEEDS_REPLAN** for the literal conflict between private-catalog verification and the old blanket no-root connection sentence. Parent-provided review provenance: 13 files, manifest `ed892b31909a8876d7ebc0a8e544fdd6d8d6c5048d2609c644990f23be5b18f3`; not a new review executed by this planning worker.
- Owner's bounded superseding SQL decision: https://github.com/rocker-code/m2t/issues/45#issuecomment-7167431878. The prior persistent-environment decision remains in force outside this explicit exception.
- Planning changes only: SQL delta, design decision 10 and task 6.5 obligations. All 39 tasks and 30 completed states are preserved. No implementation or stateful test was performed for this revision.
- The new pin hashes the exact current eleven artifacts, including actual progress checkboxes, without reconstructing the old review-time snapshot. Base remains `62212189ad54db488c649ae0ada7fd2852ad475b`; pin is local content, not a commit or published artifact.

| Requirement/scenario | Plan | Proving obligation, not executed evidence |
| --- | --- | --- |
| Existing isolated database only; private administrative data requested | 6.5: caller SQL exclusively scoped, no root/fallback or grant expansion | `tests/cli/db-sql.bats`, `tests/live/db-sql.sh`: scoped identity, catalog/mysql/cross-worktree/scope/job denial, wildcard/extra-grant refusal |
| Isolated read-only SQL admission verification; fixed metadata verification | 6.5: isolated fixed-query control plane, no caller bytes | CLI transport instrumentation plus owned live SQL fixture: fixed metadata queries only, scoped caller connection, no admin config/credentials in caller/runtime |
| Unverifiable or pending target | 6.5: fail closed, never repair/reconcile | CLI/live absent/conflicting catalog/ownership/authentication/grants, pending journal/deletion, stopped service and ambiguous quiescence; no caller SQL, startup, provisioning or database/catalog/ownership/grant mutation |
| Continuously locked verification and execution | 6.5: retain admission/scope lock through accounting | CLI/live busy 73 and competing teardown/reset/test attempt during verification and execution, without a release/reacquire gap |
| SQL verifier authority confinement | 6.5: isolate helper secrets and diagnostics | CLI/live success/failure secret sentinels, no catalog/ownership/config leakage, malicious caller input cannot choose admin queries; filesystem read-only alone is not proof |
| Unmodified literal input, XML, status/effects and recovery requirements | 6.5: preserve current-main contracts | Existing CLI/live multiline/stdin/XML/UTF-8/multiple-result tests, native nonzero status and partial-effects warning, GraphQL invalidation before SQL and after interruption |

Existing lower-level ownership/grant/catalog-denial tests are historical supporting evidence only; they do not prove the new public SQL adapter. Strict OpenSpec validation and whitespace checks are planning gates, not implementation acceptance. Parent must obtain an independent review of the exact new pin before handing off to fresh Apply.

## Independent SQL follow-up — ready for apply

**READY FOR APPLY** for exact content pin `0d70c8f9c01e1de838e4371a296a063a8dd828b43987ed50bdbc4387309d66db`, base `62212189ad54db488c649ae0ada7fd2852ad475b`. This supersedes the pending-review status above for this revision only.

Parent reported independent reviewer `ses_dee27d160ffeatttGa1ScNo86q` verified all eleven artifact hashes before and after review and the live owner decision https://github.com/rocker-code/m2t/issues/45#issuecomment-7167431878, returned READY FOR APPLY and found no actionable contract findings. This is attributed independent review evidence supplied by the parent, not a review or test rerun by this planning worker.

Approval covers only the bounded SQL contract: isolated fixed trusted read-only administrative metadata verification, no caller SQL or administrative authority/secret disclosure, exclusive scoped caller execution, no start/provision/repair/reconcile/grant or database/catalog/ownership mutation by verification, continuously held admission/scope locks and preserved SQL/GraphQL compatibility. It does not approve implementation, complete task 6.5 or any final gate, or authorize publication. Progress remains **30/39**; the exact pin and all eleven pinned files remain unchanged. Parent coordinates reservation handoff to fresh Apply; this planning worker remains idle holding its reservation.
