# Global Distribution

## Purpose

Provide consistent user-wide m2t installations and explicit updates without manual skill, script or Docker synchronization.

## ADDED Requirements

### Requirement: Shell entry points
The distribution SHALL expose install.sh and update.sh consumable with curl piped to POSIX sh. Each invocation SHALL resolve the latest main revision once, verify complete downloaded resources before executing or activating them, and use existing private GitHub access without logging credentials.

#### Scenario: Install through dash
- **WHEN** an authenticated user pipes install.sh to dash with all prerequisites available
- **THEN** the bootstrap downloads a complete verified installer for one resolved commit and invokes it without requiring a manual clone or PATH symlink

#### Scenario: Failed download
- **WHEN** a resource is denied, truncated, missing or has an unexpected blob hash
- **THEN** no incomplete package becomes active and the failure is visible
- **AND** documentation states that an outer curl failure can yield a successful pipeline status without pipefail

### Requirement: Global package
The installer SHALL install the CLI, scripts, Compose resources and only the own m2t skill under the user's HOME/XDG directories, with global discovery paths for OpenCode and Codex. It SHALL work from outside any project and SHALL preserve project files and unrelated skills.

#### Scenario: Two projects
- **WHEN** the installed CLI is invoked from two different worktrees
- **THEN** both use the same global package and retain existing worktree isolation

### Requirement: Published runner update
Install and update SHALL explicitly pull the default runner for the resolved package revision even when cached, verify its full revision label and retain its immutable digest for new executions. A missing or mismatched publication SHALL fail before package activation. Explicit M2T_RUNNER_IMAGE choices SHALL remain effective at runtime without being overwritten.

#### Scenario: Existing image and new revision
- **WHEN** update.sh runs with an older installation and cached runner
- **THEN** it pulls and validates the published runner and activates the matching package with observable revision and digest

#### Scenario: Publication unavailable
- **WHEN** the matching runner cannot be pulled or its revision does not match
- **THEN** the prior active installation remains usable and update returns nonzero

### Requirement: Safe activation
Updates SHALL serialize, prepare a complete immutable version before activating it, and retain older versions needed by running commands. Reinstallation SHALL be idempotent. Conflicting files, directories or foreign links SHALL be preserved and diagnosed before activation; temporary failures SHALL not leave a broken previously working installation.

#### Scenario: Conflict and concurrency
- **WHEN** a destination belongs to another installation or two updates overlap
- **THEN** foreign resources are preserved and updates do not mix versions

#### Scenario: In-flight command
- **WHEN** update activates a new version while an older command runs
- **THEN** the older command retains its resolved resources and new commands use the complete new version

### Requirement: Observable completion
The installer SHALL verify the installed CLI and managed skill paths, show stages and effective package/image identity, and report any PATH or new-session action precisely. It SHALL not clean caches, change hooks, install agents, or remove runtime records.

#### Scenario: PATH absent
- **WHEN** installation succeeds but the user's bin directory is absent from PATH
- **THEN** the installer reports the absolute usable command and required PATH action without claiming the current shell can resolve m2t
