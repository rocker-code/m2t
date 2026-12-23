# Design

## Context

At `3738886`, `e2e.py` resolves the Git worktree before reading application inputs. `e2e_inputs.py` checks paths, modes and bytes against `HEAD`, but filters and requires `src/` paths. The coordinator also hardcodes `src` for both dependency operations and the absent-ID check. Compose, `e2e_runtime.py` and `runner/bin/m2t-e2e` agree on `/app/src`, including vendor verification and baseline restore. See [proposal](proposal.md) for the user impact.

## Goals / Non-Goals

**Goals:** Make one validated application selection feed the input checks, Composer and runtime copy. Keep the original owner reachable independently of the current source tree.

**Non-Goals:** Change the environment identity format, move runner mounts, introduce a second discovery scheme for suites, or give E2E containers access to the checkout.

## Decisions

### 1. Resolve the application inside the existing Git owner

Keep `environment.resolve_project` and the current worktree, scope and ID locks. Read only the Git root's `.m2t/config.json`, including when invoked from a module. Reuse `project.py`'s safe settings reader, v1 defaults, relative-path checks and explicit-root validation. Use `src` directly if settings are absent. Never run automatic candidate discovery. Reject malformed files, unsafe components and inaccessible selections; distinguish absence from an unsafe link.

Treat the settings as a host selector. Only the normalized root affects E2E selection; the settings file stays out of the application copy. Validate the schema and path safety without opening suite inputs or requiring their presence. The full suite resolver would search for nested projects or inspect unrelated test paths. Its behavior stays unchanged for `unit`, `test` and `graphql`.

### 2. Select committed files once per snapshot and preserve both path bases

Build the approved file list from `HEAD` in `e2e_inputs.py`. Resolve application paths by components relative to the selected root. Validate the five required files, preserve the regular-file, mode, byte and revision checks and reject missing or altered selected inputs. Use the same list for validation, copying and computing the installation fingerprint.

Apply exclusions **before opening file contents**. Preserve E2E secret and runtime exclusions, including `pub/media`, `pub/static`, test runtime settings and generated directories. Exclude project metadata, other adapters and functional GraphQL fixtures from the general application copy. Reuse the project boundary rules for nested `.git` files/directories and Magento installations. Check committed markers as well as local boundaries so deleting a sibling's marker locally cannot admit its tracked files. An ordinary module with only `composer.json` remains eligible.

Select `.m2t/e2e/<name>/adapter.json` and only its declared scripts separately. Resolve `dump` and `template` from the Git root using the existing adapter grammar. Allow those specific test inputs through their file-type exclusions only; reject paths through another checkout, sibling installation, protected directory or link. This also covers a declared template under the selected application. A broad copy from `.` would include unrelated adapters and local files.

### 3. Preserve the real Composer directory and a fixed runtime layout

```text
Git worktree              Private dependency input       Private runner
shop/web/<file>   -->     shop/web/<file>         -->    /app/src/<file>
.m2t/e2e/demo/... ---------------------------------->    /app/.m2t/e2e/demo/...
declared dump/template ----------------------------->    isolated install inputs
```

Stage the approved application at its original project-relative path, including `.`. Pass that directory to both `Store.describe` and `Store.prepare`. `dependency_revision.py` already includes the Composer directory in its key. Flattening every layout to `src` before this step would lose that distinction. Keep the fixed Composer credential check on cold and warm `up`.

When packaging the verified bytes for the runner, map the application to `/app/src`. Keep the adapter and scenario locations stable; give declared dump/template inputs distinct private destinations outside the mapped application tree and pass the matching relative paths to `prepare`. Reject destination collisions. This avoids changing the runner's working directory, vendor mount, HTTP server and reset exclusions. The runner receives only the private copy.

### 4. Separate compatibility from retirement

Keep the existing environment digest. Including the application root there would hide the old sandbox when the selection changes. Record the normalized root in the private E2E journal and retain original project-relative paths in the input fingerprint. Existing v1 journals without a root describe `src` only; require the same verified fingerprint and all existing proofs before reuse. Preserve the legacy fingerprint for unchanged `src` inputs.

Recheck the selection across validation, copying and installation, before mutation and before returning ready URLs. Compare the bound root before any operation that could stop an existing listener or restore data. If inputs drift during preparation or mutation, withhold readiness and retain the existing failure and recovery protections. Keep the total deadline, host GraphQL probe and credential, vendor, baseline and ownership checks.

| Situation | Result |
| --- | --- |
| Valid layout, no registration | `status` reports `stopped` without provisioning. `seed` and `reset` retain `recovery_required`. |
| Invalid configuration or changed root | Return 78 with null URLs and selection-specific English guidance. Use `incompatible` for a root mismatch; keep `adapter` for invalid adapter or committed inputs and `worktree` (65) for an invalid Git target. |
| Owned `down --dry-run` | Build the verified preview first. Preserve it if the subsequent readiness check reports incompatible inputs or a corrupt baseline. |
| Owned `down --yes` | Revalidate ownership, locks, daemon, resources and database independently of application inputs. Allow exact removal and repeat `stopped` without a valid current installation. |

Keep public JSON v1 unchanged. Handle expected selection failures explicitly so they cannot become generic ownership failures. Preserve bounded English guidance and private diagnostics for unexpected errors.

## Risks / Trade-offs

- [A previously ignored configuration changes the target] → Fail before mutation, explain the selection and keep the original data available for verified recovery.
- [A root change during a long build mixes inputs] → Use one private copy, recheck the root and fingerprint and reject drift before publishing readiness.
- [A small synthetic layout passes without exercising Magento] → Use the layout patterns in `tests/live/project_initialization.py` for selection tests and the real HTTP cycle in `tests/live/e2e.sh` for acceptance.

## Migration Plan

No checkout rewrite or journal migration is required. Document the change in configuration precedence before rollout. For an incompatible ID, keep the original worktree and use a fresh ID or obtain permission to retire the original selection. Before rolling back to a CLI that assumes `src`, retire authorized alternate-root sandboxes with the supporting CLI; retain that CLI for unresolved cleanup.
