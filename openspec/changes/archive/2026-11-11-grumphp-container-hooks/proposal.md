# Proposal

## Why

Issue #26 requires a normal Git commit and a manual GrumPHP invocation to run in the consumer's PHP container, without hand-built Docker mounts or host PHP. The prerequisite generic `m2t exec` is now delivered in #25 / PR #28 (`93866a791b12341e64c89e800f8f867a42f63e03`), but its isolated/no-Git default and lack of hook setup mean the issue is not already solved.

## What Changes

- Provide a project-agnostic GrumPHP invocation using the delivered `exec --git` boundary, selecting the consumer Composer directory and preserving literal argv, stdin, streams, failure status, index and worktree identity. Document explicit `--write --git` only for consumer policies that require working-tree writes; never auto-stage, commit or invoke a hook recursively.
- Add opt-in, conservative hook setup/removal that can run a normal `git commit`, including linked worktrees, without replacing existing custom hooks or changing shared `core.hooksPath` silently. Document manual composition where the active hook slot is occupied.
- Surface live project/image/vendor/access/tool/cleanup phases in hooks and pipes. Offer an explicit coverage-driver preflight for consumers whose gate requires coverage; diagnose a missing driver and document selecting/building a compatible image without relaxing the consumer's gate.
- Cover root/src Composer layouts, a second non-Magento project, paths with spaces, staged/unstaged differences, hook conflicts/idempotence, failures and non-TTY live output. Update README and the existing agent skill.

No GrumPHP task rules, consumer paths/configuration, new CI executor, global tool installation or service startup. No breaking change to `test`, `unit`, `graphql` or the existing `exec` defaults.

## Capabilities

### New Capabilities

- `git-hook-tooling`: Opt-in safe Git hook integration and consumer-owned GrumPHP execution policy.

### Modified Capabilities

- `container-php-execution`: Extend the existing generic `exec` contract only where Git's hook-provided alternate index cannot be conveyed correctly by the delivered implementation.

## Impact

The host CLI/exec Git transport, hook management, README/skill, Bats Git fixtures and isolated Docker live fixture are affected. Git's effective hooks path and linked-worktree metadata remain owned by the consumer; vendor remains protected. The runner image is replaceable via `M2T_RUNNER_IMAGE`; the stock Dockerfile lacks Xdebug/PCOV. #24 is already merged and is not reimplemented.
