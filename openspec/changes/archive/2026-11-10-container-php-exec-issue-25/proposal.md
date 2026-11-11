# Proposal

## Why

PHP/Composer tools currently require consumers to assemble Docker commands and mounts themselves. The existing `test`/`graphql` path assumes a Magento `src/` tree, a persistent test instance and database/search/broker services; it cannot safely serve project-agnostic, lightweight tooling or explicitly authorized source edits.

## What Changes

- Add `m2t [--worktree <path>] exec [--composer-dir <relative-dir>] [--write] [--git] -- <program> [args...]` with literal argv, generic Composer layout detection and an isolated source copy by default. `--write` grants access to the selected project's source; `--git` explicitly grants Git context, with write access to Git metadata only alongside `--write`.
- Reuse the runner image and proven-compatible, read-only vendor cache in a one-shot container without Magento services. Map the existing runtime-file exclusion catalog to the selected Composer directory (including the project root); when mutable local inputs make compatibility uncertain, build fresh disposable dependencies instead of trusting manifest/lock alone (always for path repositories). Preserve the existing integration/GraphQL cache identity and isolation.
- Stream safe stage diagnostics and the command's native streams by default, preserve interactive input/TTY when available, forward interruptions and return the tool's status without reporting preparation failures as tool results. Do not propagate Composer preparation credentials, host HOME, Docker socket or incidental Git metadata to the tool.
- Document access, trust, layout, progress and limitations in the CLI help, README and existing agent skill. Prove behavior with targeted CLI/Git and Docker smoke cases.

No rule configuration, hook installation, global tools, Magento service changes, generic environment manager or changes to the `test`/`graphql` permission contract are included. #24 can reuse internal primitives without becoming a dependency; #26 depends on the effective `exec` contract.

## Capabilities

### New Capabilities

- `container-php-execution`: Project-agnostic, one-shot PHP tooling execution with explicit source/Git access, compatible dependencies, native process status and live progress.

### Modified Capabilities

None: `test`/`graphql` and their existing snapshot, registry and vendor contracts remain intact; `exec` is a separate command.

## Impact

CLI dispatch and new isolated exec helpers under `skills/m2t-integration-tests/scripts/`, runner vendor preparation, Docker run setup, focused Bats/live fixtures, README and the existing agent skill. The public addition is the `exec` command and its flags; no consumer repository is modified.
