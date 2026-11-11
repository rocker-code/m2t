# Proposal

## Why

Magento developers currently need to assemble Docker mounts, PHP, vendor and PHPUnit paths themselves to run a unit test from a detached worktree. Issue [#24](https://github.com/rocker-code/m2t/issues/24) asks for a single, observable command without starting the integration stack or altering the source checkout.

## What Changes

- Add `m2t unit <src-relative-path>... [PHPUnit options]` with `--worktree`, `--config`, `--filter` passthrough and optional host JUnit output; default to the Magento unit PHPUnit XML, not the integration XML.
- Reuse the current runner image, read-only source boundary and compatible Composer vendor cache, but execute in a disposable, service-free unit environment with a fresh code snapshot on every invocation.
- Preserve native streamed PHPUnit output/status, distinguish preparation failure from test failure and reject an empty/non-executable selection rather than reporting success. Show applicable preparation, execution and cleanup stages live, including in non-TTY logs.
- Add focused CLI/runner and real-container proof; document usage, credentials, permissions and limitations in help/README/agent guidance. Keep existing integration and GraphQL commands unchanged.
- Outside scope: `m2t exec` (#25), GrumPHP/hooks (#26), Magento installation, CI reorganization and modifying consumer tests to suit the environment. No hard dependency on #25; coordinate shared CLI/vendor interfaces during merge review, without consuming an unmerged design.

## Capabilities

### New Capabilities

- `magento-unit-execution`: selection, isolation, dependency reuse, live observability and results of Magento unit tests through the `m2t unit` CLI.

### Modified Capabilities

None; existing integration/GraphQL and run-registry requirements remain intact. Any later decision to record unit runs in the persistent v1 registry must separately review the registry contract; this proposal does not assume that extension.

## Impact

`skills/m2t-integration-tests/scripts/lib/` (CLI/runner orchestration), `runner/bin/` (unit runner and snapshot reuse where suitable), existing `runner/Dockerfile` image if needed, tests under `tests/cli`, `tests/runner` and `tests/live`, README/help/agent skill. No heavy-service Compose invocation, Magento database or host PHP requirement. Composer auth remains restricted to the existing one-shot vendor preparation container; source and generated artifacts stay isolated from the original worktree.
