# Design

## Context

`prove-consumer` initializes and checks out the fixture under `umask 077`. The host can verify the revision, but UID 10001 cannot traverse the resulting `0700` root or read `0600` inputs. `runner/bin/m2t-phase-lib.sh` rechecks `/src` before publishing phase success. Hosted stderr is private, so the local reproduction explains one failure path without ruling out others.

## Goals / Non-Goals

Allow that recheck while preserving the private host boundary. Keep the runner identity, installed CLI, GraphQL mount, proof checks and release permissions unchanged.

## Decisions

- Create a fresh `release-fixture` parent (`0700`) under `077`, failing if it already exists. Initialize `release-fixture/project` and fetch the pinned revision under `077` so `.git` remains private. Keep masking, suppressed output and fetch-only authentication.
- Set only the new project root to `0755` before materializing tracked paths. Scope `022` to the detached checkout so directories and executables are `0755` and regular files are `0644`. Changing the checkout mask alone leaves the root inaccessible. Avoid recursive permission changes and following symlinks.
- Pass `release-fixture/project` to `scripts/smoke-released-search.sh`. The existing GraphQL Compose definition binds that worktree read-only at `/src`. Keep the private parent outside the mount and remove it through existing unconditional cleanup.

## Risks / Trade-offs

- A host-owner read test can miss this regression. Execute the workflow checkout against a temporary local Git repository and inspect actual mode bits. The separate container reproduction checks effective access.
- Broader permissions could expose private data. Test the parent, `.git`, credential handling and an external symlink target alongside the project inputs.

## Migration Plan

Use the reviewed revision for a new protected tag. If proof fails, keep completion and promotion blocked and follow the existing recovery procedure. Leave prior tags and immutable images intact.
