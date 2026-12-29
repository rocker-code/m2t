# Proposal

## Why

Agents need to commit and push in projects using PHP hooks such as GrumPHP on machines without PHP. M2T should supply the environment using the existing checkout and hooks without changing the developer's Git workflow.

## What Changes

- Add `m2t [--worktree <path>] git <subcommand> [args...]` for containerized Git and PHP on the real checkout, from `status` and `add` to `commit` and `push`.
- Run existing hooks with project dependencies. Preserve Git results and block operations on hook rejection or unusable configured hook paths.
- Mount all of `~/.composer` read-only for `m2t git`. Allow overrides only in `.m2t/config.json`.
- Enable networking and SSH authentication only for explicit `push`, mounting the selected key (`id_rsa` by default or `id_ed25519`) and `known_hosts` read-only.
- Publish `docs/git/README.md` with examples, complete configuration, requirements and diagnostics. Teach the workflow in the distributed skill.
- Exclude new authenticated transports, remote operations beyond `push` and mount changes for `exec`, `unit` and test suites.

## Capabilities

### New Capabilities

- `container-git-workflow`: containerized Git for the real worktree, consumer hooks, mount configuration and SSH push.

### Modified Capabilities

- `project-initialization`: recognize optional `git` settings in v1 configuration while retaining test path validation and existing options.
- `agent-test-guidance`: teach agents the Git command and public guide, preserving results and authorization boundaries.

## Impact

CLI, project configuration, runner, executor and dependency preparation integration, module distribution, documentation and tests. Mounting `.composer` is specific to `m2t git`; existing credential policies remain in force.
