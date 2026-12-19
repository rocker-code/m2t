# Tasks

## 1. CLI and project inputs

- [ ] 1.1 Add E2E dispatch, help, selectors and result handling to the distributed scripts. Exercise every action with closed stdin in `tests/cli/e2e.bats`; assert one JSON object, safe failures including parser errors, exit codes and bounded stderr. Check existing help and GraphQL command tests.
- [ ] 1.2 Implement adapter validation and protected copying. Provide versioned synthetic Rancho and independent demo adapter examples under `tests/fixtures/e2e/`. Cover invalid manifests, symlink ancestors, input drift, protected runtime files and unknown scenarios before writes. Document the contract and invocation examples in `docs/wiki/E2E.md` and validate both examples against the parser.

## 2. Ownership, publication and retirement

- [ ] 2.1 Extend V2 identity, locks, vendor job propagation, DB ownership, runtime, Minimum and diagnostic checks. Extend `tests/cli/environment.bats`, database and search ownership tests for distinct worktrees/scopes/IDs, invalid stored identities, conflicts and unchanged existing selectors. Confirm public SQL remains limited to existing scopes.
- [ ] 2.2 Add E2E Compose services and fixed-target relay. Extend `tests/compose-config.sh` with explicit E2E binding, private network, mount, peer and Minimum assertions while preserving existing no-port checks. Document local daemon limits. Exercise the topology on Docker before using consumer inputs.
- [ ] 2.3 Implement private operation state, read-only status, admission, preview and exact confirmed retirement. Extend `tests/cli/environment-lifecycle.bats` and live lifecycle coverage for active HTTP, changed ownership, concurrent locks, generic cleanup protection, partial provisioning/removal and retry. Verify missing consent never prompts or deletes.

## 3. Magento lifecycle

- [ ] 3.1 Extract reusable runner configuration, phase, index and baseline checks. Implement fresh and test-dump setup, private baseline capture and compatible reuse. Add `tests/runner/e2e.bats` for receipt mismatch and phase counts; rerun GraphQL phase, hygiene, snapshot and probe tests unchanged.
- [ ] 3.2 Implement host readiness, total deadline and interruption handling across preparation. Reuse `tests/runner/graphql-probe-router.php` cases for a host probe test including errors, redirect and missing data. Inject delayed lock, child and HTTP stages in CLI tests; verify no stale or late success.
- [ ] 3.3 Implement scoped scenario execution and reset under verified quiescence. Cover partial writes, interrupted restoration, damaged baseline, blocked reuse and successful recovery in runner/CLI tests. Document state, failure codes and safe recovery in the E2E guide.
- [ ] 3.4 Add an opt-in `tests/live/e2e.sh` driver for pinned disposable inputs and independent host requests. Check client-visible seed, mutation, reuse, reset and repeat, then test concurrent isolation and teardown. Include failure injection and an owned cleanup finalizer; use the preflight and matrix below.

## 4. Agent and consumer handoff

- [ ] 4.1 Update `skills/m2t-integration-tests/SKILL.md`, README and wiki navigation. Cover selection, same-worktree resume, result checks, endpoint handoff and authorized recovery without raw logs or Docker access. Verify with `tests/installer/agent_guidance_test.py` and `distribution_test.py` including required E2E payloads in `scripts/install.py` and both install destinations.
- [ ] 4.2 Provide a reproducible CI example alongside the local HTTP example, with reviewed pinned inputs, run/job/attempt IDs, private prerequisites and unconditional scoped cleanup. Extend installer workflow checks and exercise success and forced client failure, preserving failure status without uploading secrets or raw logs.

## 5. Integrated verification

- [ ] 5.1 Run the focused samples before broad tests, then the real T1–T7 proofs below. Record exact revisions, commands, bounded outcomes, cleanup and evidence per row. Recheck unchanged integration and private GraphQL behavior with the candidate.
- [ ] 5.2 Run the repository suites and applicable checks from `.github/workflows/runner-image.yml`: ShellCheck and distribution syntax, installer and benchmark discovery, `tests/run.sh`, runner and Minimum smokes including checksum rejection, benchmark PHP syntax and Compose rendering. Record failures and pending hosted checks separately.

## Preflight and evidence matrix

Planning base: `2d42ff14a530ca3644bd3beaa52e3ba69ea7f2d5`. Recheck `AGENTS.md`, `docs/wiki/Desenvolvimento.md`, `.github/workflows/runner-image.yml`, `.github/workflows/graphql-consumer-example.yml`, the distributed skill and current external develop policies before executing. The current CLI tests use synthetic worktrees; `tests/live/graphql-probe.sh` uses a router inside a container. Neither supplies a real Magento. `tests/live/magento-continuation.py` binds an older private fixture and image to a specific run.

Before expensive runs, confirm discovery, paths and authorized disposable fixtures. The GraphQL CI example pins Rancho `48a85a6d1a4de6efc1a3af850d68eb39c25f0974`; verify access, compatible synthetic inputs and exact revision before reuse. Supply a separately pinned Magento project for demo with its own lock, configuration and scenario, without Rancho or PHPUnit inputs. Have the fixture setup assemble reviewed inputs in disposable copies before invocation. Record source paths and fingerprints, candidate CLI/runner/Minimum identities, Docker/Compose and tool versions, capacity, dependency parity with the lock and actual package/executable presence. Verify config takes effect before installation and host readiness. Only M2T handles credentials.

Identify the actual mounted source and owner of each resource. Use distinct canonical roots, state, job IDs, ports, databases, networks and writable storage; serialize shared daemon resources and fixed image tags used by `tests/run.sh`. Use an isolated executor for destructive cleanup tests. Record each owned selection and finalizer outcome; retain ambiguous resources. Missing consumer inputs, prerequisites or isolation block the affected proof. Never substitute another checkout, mocked HTTP or a historical result.

| ID | Acceptance / failure prevented | Implementation and focused sample | Proving check | Evidence |
| --- | --- | --- | --- | --- |
| T1 | Live API survives CLI; seed visible outside runner | 1.2, 2.2, 3.1–3.4; existing `cmd_graphql.sh` assumes PHPUnit and internal probe | Docker + Rancho test adapter: separate client queries returned URL after exit, seeds a synthetic indexed product and reads it by SKU from another process; no PHPUnit | Pending |
| T2 | External adapter without Rancho coupling | 1.2, 3.1, 3.4; fresh adapter and no functional XML in fixture | Repeat T1 on independent Magento with distinct data and settings, same CLI/image; compare checkout hashes, modes and owners on success and rejection | Pending |
| T3 | No implicit hygiene or baseline drift | 3.1, 3.3–3.4; `m2t-graphql-phases.sh` normally restores dirty data | Mutate via HTTP, repeat up, assert same URL/data and zero repeat import/install/upgrade/full reindex; reset and verify SQL-backed data, search, files, caches, sessions and queues, then reseed | Pending |
| T4 | Port, network and ownership isolation | 2.1–2.3, 3.4; `environment_lifecycle.py` assumes quiesced HTTP; existing Compose tests forbid ports | Two live IDs plus another worktree, same-token private GraphQL and integration controls. Verify distinct bindings, denied lateral DB/HTTP and external egress, active cleanup guards, lock contention, double down and port release; recheck neighbors | Pending |
| T5 | No false ready or unintended writes | 1.1–1.2, 3.1–3.4; extend probe-router and interruption fixtures | HTTP 200 with errors, unsafe/unknown adapter, absent scenario, interrupted seed/reset and corrupt baseline. Assert sanitized errors, no cross-write, no access to partial data and only verified recovery | Pending |
| T6 | Agent discovers and resumes by ID | 1.1, 2.3, 4.1–4.2; installer stubs only prove packaging | Two real fresh sessions with candidate skill and public CLI on PATH: start/seed, resume from ID, pass URL to client, reset/down. Observe preparing/failed/stopped without provisioning. Record session evidence and CI failure cleanup | Pending |
| T7 | Total timeout prevents suite launch | 3.2, 3.4, 4.2; existing probe timeout covers only one phase | Force lock, preparation and probe delays. Measure bounded return and assert nonzero timeout JSON, null URLs, safe guidance, no client launch or late publication and intact neighbor | Pending |

## Workflow follow-up

- Preserve the matrix in delivery evidence. After verification and archive, recheck the mandatory local suite on the exact clean final commit. Report reproducible commands, revisions, results, cleanup and applicable hosted checks in the PR; distinguish candidate verification from published-image evidence.
