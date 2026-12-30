# Tasks

## 1. Freeze inputs and route suites

- [x] 1.1 Compare AGENTS.md, CONTRIBUTING.md, installed develop WORKTREES/TEST_STRATEGY and design producer pins with current policy, package and fixture. Verify all 18 checksums, v1 selectors, XML, native methods and lock versions; record differences and resolve the release pair risk before delivery without weakening release proof.
- [x] 1.2 Route every suite through current root, active package and #141 role records. Extend focused CLI and installer tests for source and packaged selection, package changes, explicit valid overrides and R3 conflicts, unsupported versions and incompatible locks. Verify bounded English hints, no incompatible reuse and unchanged files; document errors and supported overrides.
- [x] 1.3 Bind verified roles to suite launches and Compose, including grouped paths. Exercise compose-config, init and unit samples for exact services, no new ports, service-free unit and R6 selective missing-image recovery or bounded timeout. Verify actual runtime, lock/platform, installed Magento and service mismatches fail before success.

## 2. Protect mutable state

- [x] 2.1 Bind dependency revisions and writable generations to relevant inputs from design decision 2. Prove compatible immutable hits, changed lock/runner misses, independent vendor, generated and temporary writes, and exec/E2E regressions with the focused matrix.
- [x] 2.2 Partition engine data, tenant schemas, search and GraphQL baselines. Extend shared database and GraphQL samples for incompatible volume refusal, native integration install, matching dump/template/key, fresh index and bounded readiness. Document scoped cleanup and test retained ownership after a switch.
- [x] 2.3 Add and run a disposable lifecycle exercise after preflight: R2 alternate warm stores with distinct IDs, R4 switch all three selectors together 2.4.9 → 2.4.7-p10 → 2.4.9 in one root without manual cleanup, R5 run peers concurrently and stop only the owned test target. Compare PHP, mounts, markers and process identity, query the surviving database and index and verify files are intact. Check R6 failure cleanup leaves peers unchanged.

### Local evidence

- R1/R7: `tests/live/native-suites.py` on `77cfe6a` (m247/m248) and `6897721` (m249), fixture `0216215`. Three selections per row passed with 1/3/1 cases and 2/3/39 assertions, zero skipped. The dropdown attribute case checks three products without assuming the category count in the original discovery candidate. Each temporary unit assertion change returned native and CLI status 1; the m249 injection used `5bbb8ad`. Restored source verified. See `skills/m2t-integration-tests/compatibility.md` for versions and commands.
- R2/R4/R5: `tests/live/native-peer.py` verified two surviving m247 instances after scoped m248 GraphQL teardown, including generated code, baseline, mounts, SQL and index identity. Returning to m249 reused its service IDs and unit container. Its own post-test restore refreshed its index UUID, retaining 187 indexed documents and 2,046 catalog rows. The idle m247 peer remained byte-identical.
- R3/R6: unit, installer, runtime, shared DB and Compose samples rejected incompatible selections. Removing the disposable m249 runner tag at `0191d96` rebuilt only that runner and reused four images. The next init reused five.
- P01/P05/P08: m249 unit on `0191d96` with prepared images took 238.272 s cold and 141.532 s warm under concurrent load. Vendor build took 185 s; warm snapshot took 128.4 s. These single observations include contention. Sampled idle m249 GraphQL services used about 362 MiB, shared database 12 MiB separately, retained unit runner under 1 MiB. Successful CLI summary lines were 77–175 bytes. No peak, token or capacity claim.

## 3. Prove native results

- [x] 3.1 Adapt private configuration, flags, progress, filters and JUnit to locked versions. Extend runner samples for positive, empty, skipped, stale and failing evidence and distinguish setup errors. Prove R7 by injecting a known failing native assertion in an isolated disposable copy for each generation; compare native and CLI status and fresh failure evidence after cleanup. Verify rollback to original inputs.
- [x] 3.2 Before any expensive run, record candidate SHA, disposable Linux amd64 daemon, actual fixture mounts, selectors at invocation, discovery, sandbox and report ownership, rollback, and available build inputs. Verify installed binaries and vendor against each lock inside the prepared runner before PHPUnit. Run focused matrix first; block on divergence. Keep private logs, receipts and per-selection ownership in the handoff.
- [x] 3.3 R1: run `m2t --worktree <root> init --json` and each of `unit`, `test`, `graphql` with design paths, method filters and unique `--junit` destinations for **each** pinned store. Verify all nine fresh non-skipped executions, expected assertions and observed identities. Document tested patches, versions, service references and reproducible commands against the verified selections.
- [x] 3.4 Run `tests/run.sh` and `python3 -B -m unittest discover -s tests/installer -p '*_test.py'`. Reconcile the focused samples and required candidate checks with CONTRIBUTING.md; keep hosted `runner-image` test pending until confirmed on the exact candidate.

## Workflow follow-up

- Reconfirm proofs at final HEAD. Before handing off to #122 record on #121 the candidate and fixture pins, selected v1 paths, profile/revision, effective image refs/IDs, observed PHP, Composer, Magento, PHPUnit and services, native paths/classes/methods/filters/datasets or proven equivalents, assertions, execution counts, JUnit locations, safe failures, cleanup commands and one reproducible CI example. Keep release proof independent; #122 must verify actual execution separately from init.
