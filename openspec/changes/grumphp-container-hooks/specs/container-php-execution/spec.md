# Spec Delta

## ADDED Requirements

### Requirement: Hook-provided Git index context
When `--git` is explicitly selected, `exec` SHALL preserve a Git-provided alternate index for the selected Git top-level, including linked worktrees, without mounting an arbitrary host path or granting writes absent both `--write` and `--git`. A missing, external, unsafe or unmappable index SHALL fail before the tool runs rather than silently checking another index.

#### Scenario: Git commit supplies a temporary index
- **WHEN** Git invokes a hook with an alternate index in the selected worktree's Git metadata and `exec --git` runs a Git-aware tool
- **THEN** the tool sees exactly that index and the selected worktree, including spaces in host paths

#### Scenario: Unsafe index or insufficient authority
- **WHEN** `GIT_INDEX_FILE` resolves outside the explicitly selected Git metadata, or the requested operation tries to write Git metadata with only read-only `--git`
- **THEN** the executor does not mount the external path or modify the host index; unsafe mapping fails before running the tool and read-only Git remains read-only

#### Scenario: Ordinary invocation without alternate index
- **WHEN** `exec --git` runs without a Git-provided alternate index
- **THEN** the original delivered index and worktree behavior is unchanged, and `exec` without `--git` still has no Git access
