# container-git-workflow Specification

## Purpose

Let agents run Git on the selected checkout with containerized PHP, existing project hooks, and SSH push, without requiring PHP on the host.

## Requirements

### Requirement: Native Git command on the selected worktree
`m2t [--worktree <path>] git <subcommand> [args...]` SHALL pass literal Git arguments to containerized Git on the real selected checkout and preserve native command output and exit status. It SHALL support ordinary and linked worktrees, without requiring Magento initialization or host PHP. Git writes SHALL be limited to the checkout, its Git metadata and normal M2T-managed state.

#### Scenario: Inspect and stage real changes
- **WHEN** an agent runs status, diff and add on a linked worktree selected with `--worktree`
- **THEN** output reflects that checkout, and add updates its real index without staging files in the primary checkout
- **AND** arguments containing spaces or shell metacharacters are passed literally

#### Scenario: Plain Git project
- **WHEN** an agent runs `m2t git status` in a Git checkout with no Composer manifest and no `.m2t/config.json`, and the default paths needed by the command are available
- **THEN** the command runs without Composer installation, test initialization or Magento services

### Requirement: Existing hooks run in the PHP environment
Commit and push SHALL run the checkout's existing applicable hooks using container PHP and project dependencies, without installing, rewriting or bypassing hooks. An inaccessible configured hooks location or a hook failure SHALL block the operation and produce an actionable result.

#### Scenario: Composer project without a lockfile
- **WHEN** commit or push selects a project `composer.json` but the matching `composer.lock` is missing
- **THEN** dependency preparation reports the missing lockfile before running Git; the global Composer home does not replace either project file

#### Scenario: GrumPHP commit without host PHP
- **WHEN** a project with a supported existing GrumPHP pre-commit hook is committed through M2T on a machine without PHP
- **THEN** the hook runs once with the real selected worktree and commit index, the project's configuration and its prepared vendor
- **AND** rejection prevents the commit and leaves its diagnostic available

#### Scenario: Configured hooks path unavailable
- **WHEN** the configured hooks path cannot be reached in the container, such as an absolute path available only on the host
- **THEN** commit or push fails before changing HEAD or publishing refs and identifies the path problem without altering Git configuration

### Requirement: Read-only Composer folder for Git invocations
Every containerized `m2t git` invocation SHALL receive the complete selected Composer directory in read-only mode, defaulting to `$HOME/.composer`. `.m2t/config.json` SHALL be the only override. M2T SHALL neither modify the mounted folder nor copy its credentials or configuration into persistent artifacts.

#### Scenario: Default and custom Composer paths
- **WHEN** a Git invocation uses either the default directory or an existing alternate directory selected by the project's configuration
- **THEN** Git and its hooks can read that directory as the Composer home but writes to the mounted directory fail
- **AND** any Composer cache writes needed by M2T go to M2T-managed storage

#### Scenario: Missing or invalid Composer directory
- **WHEN** the selected Composer directory is absent, unreadable or invalid
- **THEN** M2T reports the selected path or configuration field and stops without creating it, falling back to another directory or running Git

### Requirement: Invocation-scoped push over SSH
An explicit `m2t git push` SHALL use the selected repository's SSH remote and make the configured SSH identity and `known_hosts` available read-only for that invocation. Default files SHALL be `$HOME/.ssh/id_rsa` and `$HOME/.ssh/known_hosts`. The identity selection SHALL support `id_ed25519` via project configuration. Other Git subcommands SHALL receive neither network access nor SSH mounts.

#### Scenario: Push with an existing pre-push gate
- **WHEN** the repository has an SSH remote, valid selected SSH inputs and an existing PHP pre-push hook
- **THEN** the same checkout's hook runs with PHP; publication succeeds only if Git and the hook succeed
- **AND** neither an accepted nor a rejected push modifies the mounted developer files

#### Scenario: Missing identity or unverifiable server
- **WHEN** the selected key or known-hosts file is missing or the server identity cannot be verified
- **THEN** the push fails without falling back to another key, disabling host verification, editing a developer file or publishing refs

#### Scenario: Local operation after push
- **WHEN** an agent runs status or commit after a push
- **THEN** the later command cannot use the previous invocation's network access or SSH mounts

### Requirement: Git workflow configuration guide
The project SHALL ship `docs/git/README.md` explaining the full configuration of `m2t git`, including worktree selection, existing hooks, Composer and SSH defaults and overrides, read-only mounts, SSH host verification, and actionable diagnostics.

#### Scenario: Developer configures and verifies the workflow
- **WHEN** a developer follows the guide in a project using GrumPHP and SSH
- **THEN** the guide demonstrates status, add, commit and push, shows a valid `.m2t/config.json` example, and explains which mount paths are exposed without requiring changes to host Git hooks
