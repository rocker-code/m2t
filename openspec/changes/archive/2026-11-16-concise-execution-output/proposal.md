# Proposal

## Why

Issue [#46](https://github.com/rocker-code/m2t/issues/46) replaces noisy live operational output with a bounded result while retaining complete, private host logs for diagnosis. The current test/GraphQL registry already persists logs, but forwards both streams; unit and exec have no equivalent durable log.

## What Changes

- **BREAKING**: `m2t test`, `graphql`, `unit`, and `exec` return bounded operational summaries or errors instead of streaming Composer, Magento, PHPUnit, per-test progress, and arbitrary tool output. No `--verbose` or alternative streaming mode; retain literal arguments, stdin and exit status.
- Persist complete captured output across normal completion, preparation failure and catchable interruption, including unit/exec; expose an absolute host log path in failures, a real phase/status, duration and only evidenced test counts. Do not convert log I/O failure to a fictitious successful evidence record.
- Reuse private XDG run storage and existing run IDs/metadata for test/GraphQL; use separate durable unit/exec receipts without silently extending the `m2t.run` v1 schema or changing `runs` query semantics. Keep reports, checksums, exports and cleanup safety.
- Update conflicting live-output specs and tests, CLI/help, README and installed `skills/m2t-integration-tests/SKILL.md`. Preserve results explicitly requested as data (future `db:sql`), and document the difference between human output and existing structured `runs --json`.
- Measure before/after returned bytes and lines and check complete retained log, without claiming token savings.

## Capabilities

### New Capabilities

- `execution-output-policy`: bounded execution-command output, persistent diagnosis and truthful failure reporting across all four command families.

### Modified Capabilities

- `container-php-execution`: replace exec's live native-stream requirement while preserving literal invocation, stdin, status and resource isolation.
- `magento-unit-execution`: replace native PHPUnit streaming and live phase announcements with persisted diagnosis and bounded result.
- `graphql-functional-execution`: replace live PHPUnit output with bounded host result without weakening reports or sandbox cleanup.
- `test-run-observability`: retain detailed stage/per-test diagnostics in the log, not as default terminal output.
- `test-run-registry`: replace forwarding tee/live-output preservation with private log capture and truthful log availability while preserving v1 run semantics.
- `grouped-test-execution`: bound manifest/batch child output without weakening batch evidence or resume semantics.

## Impact

Shell CLI, test/GraphQL run registry and batch forwarding, unit/exec execution and cleanup, runner progress, Bats/Docker fixtures, docs and agent skill. Existing run metadata, JUnit, timings, checksum verification, export privacy, status queries, selection and `exec` source/Git authority remain intact. Related #39 consumes the final contract; #45's vendor-cache behavior and #47's new SQL command remain separate. No dashboard, automatic log reading, external deployment or numerical token claim.
