# Tasks

## 1. Configuration and local Git

- [x] 1.1 Recognize and validate optional `git` in v1 `.m2t/config.json` with the specified defaults and path rules. Cover legacy config, alternative paths, invalid inputs and preservation by `init`, keeping mounts unavailable to test commands.
- [x] 1.2 Add `m2t git` to the CLI and reuse checkout selection, metadata translation and helper lifecycle. Verify native output and status, literal arguments, status without Composer, staging in a linked worktree and absence of networking and SSH mounts.
- [x] 1.3 Mount the entire Composer home read-only for Git with M2T-managed writable cache. Verify configuration reads, write rejection and missing path diagnostics without changing credential policies for `exec` and suites.
- [x] 1.4 Create `docs/git/README.md` with syntax, worktree selection, local settings and verified status, diff and add examples. Link it from the command reference.

## 2. Hooks and PHP dependencies

- [x] 2.1 Reuse `vendor` preparation for Git operations with hooks using the selected read-only Composer directory. Check cold build, compatible reuse and authentication separation from the existing executor.
- [x] 2.2 Resolve existing hooks and commit with the correct PHP environment and index. Cover passing and failing GrumPHP without host PHP, linked worktree, accessible custom hook and inaccessible path blocking commit. Document commit examples and limits for host-dependent hooks.

## 3. SSH push and distribution

- [x] 3.1 Add runner SSH support and enable networking and key and `known_hosts` mounts only for direct `push`. Test with a fixture SSH remote: accepted push, PHP `pre-push` rejection without ref updates, alternative key, invalid inputs and absence of SSH mounts on the next invocation. Document complete configuration, diagnostics and read-only behavior.
- [x] 3.2 Ship modules and runner requirements through packaging. Update `skills/m2t-integration-tests/SKILL.md` with the public command, write and publication permissions and guide link. Verify the packaged command and accessible skill documentation.

## 4. Integration

- [x] 4.1 Run `status` → `add` → `commit` → `push` in a fixture project without host PHP, with PHP hooks and a controlled SSH remote. Verify expected refs and preservation of mounted developer directories and files, existing hooks and Git config. Run regressions for existing `exec`, hook and configuration workflows.
