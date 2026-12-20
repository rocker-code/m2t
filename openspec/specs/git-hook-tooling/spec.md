# git-hook-tooling Specification

## Purpose
Allows consumer-owned PHP quality gates to run during ordinary Git commits through an opt-in container hook, without replacing consumer hook policies or changing Git state automatically.

## Requirements

### Requirement: Consumer-owned GrumPHP execution
The CLI SHALL offer a documented manual GrumPHP command through the generic container executor, using the selected project's Composer directory and its own installed dependencies and configuration. It SHALL NOT embed GrumPHP tasks, consumer rules, or require Magento services.

#### Scenario: Manual execution in two Composer layouts
- **WHEN** an operator runs GrumPHP in a root-Composer project or a `src/` Composer project, including a non-Magento project
- **THEN** the tool runs from that project's selected Composer directory using its own vendor and configuration, without host PHP or a hand-built Docker command

#### Scenario: Missing tool or invalid project
- **WHEN** the selected project lacks the GrumPHP binary, Composer directory or required dependencies
- **THEN** the command fails clearly without claiming a successful gate or silently installing a host-global tool

### Requirement: Safe opt-in Git hook setup
Hook setup SHALL be opt-in and repeatable, and SHALL never silently replace an existing executable hook, alter an effective `core.hooksPath`, or overwrite files in an external/shared hook directory. It SHALL expose a manual composition path for occupied slots and reversible removal of only its own unchanged hook.

#### Scenario: Fresh normal checkout and repeated setup
- **WHEN** a user enables the managed pre-commit hook on a project with an empty effective hook slot and repeats setup
- **THEN** a normal `git commit` runs the project gate once, and the repeat does not create wrappers, duplicate executions or alter unrelated hooks/configuration

#### Scenario: Existing hook or configured hooks path
- **WHEN** the effective pre-commit hook already exists or `core.hooksPath` points at an existing custom hook directory
- **THEN** setup never overwrites or silently chains it; it either installs only into an unoccupied, explicitly authorized effective slot or reports exact manual composition steps without modifying existing hooks or the config

#### Scenario: Shared linked-worktree hook slot
- **WHEN** a linked worktree's effective hook path is shared with other worktrees
- **THEN** setup requires explicit acknowledgement of that shared scope before writing; a managed hook resolves the invoking worktree dynamically instead of pinning another checkout's location

#### Scenario: Removal after user edit
- **WHEN** the installed hook has been edited or replaced since setup
- **THEN** removal refuses to delete it and leaves all custom and shared configuration untouched

### Requirement: Git-correct pre-commit gate
The managed hook SHALL run the project's GrumPHP gate with Git metadata for the invoking checkout and propagate the gate's status to Git. It SHALL preserve the calling commit's identity, arguments and available stdin, and SHALL NOT stage, commit, chmod, chown, recurse into another commit or apply corrections by itself.

#### Scenario: Green and red linked-worktree commits
- **WHEN** a normal commit in a linked worktree whose path contains spaces passes or fails the consumer's gate
- **THEN** it is allowed or blocked respectively, the checked index and worktree are the invoking checkout's, and the host Git author's configured identity remains unchanged

#### Scenario: Staged and unstaged edits with optional fixer
- **WHEN** a file differs between the index and worktree and the consumer offers, but does not authorize, a correction
- **THEN** GrumPHP receives the actual index and project state; m2t neither stages changes nor applies a fixer, and the index remains unchanged

#### Scenario: Explicit writable consumer policy
- **WHEN** the user opts into a documented writable project-and-Git mode required by the consumer's correction or report policy
- **THEN** writes occur only under the invoking host UID/GID with protected vendor; m2t itself does not mutate Git or choose whether GrumPHP corrects files

### Requirement: Live and actionable gate diagnostics
The hook SHALL inherit the generic executor's live safe progress, native tool streams and original failure status even with no TTY. A consumer that declares a coverage-driver requirement during setup SHALL receive an explicit preflight diagnostic when its selected image has no enabled coverage driver; the hook SHALL NOT run the gate in that state or weaken it.

#### Scenario: Slow setup and failing pipe
- **WHEN** dependency preparation is slow and GrumPHP emits output before failing while hook output is piped
- **THEN** relevant project/image/vendor/access/tool/cleanup stages and native output appear before completion, with the gate status and without credentials or arbitrary argv in progress messages

#### Scenario: Missing coverage extension
- **WHEN** a consumer enables the coverage-driver preflight for its coverage-dependent GrumPHP gate and its selected image lacks an enabled Xdebug or PCOV coverage driver
- **THEN** the hook fails before the gate, identifies the missing capability and explains how to supply an appropriately configured image, without disabling the coverage task or changing a threshold
