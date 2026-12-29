# Common workflows

## Inspect before discarding state

```sh
m2t --worktree "$project" doctor
m2t --worktree "$project" status
m2t --worktree "$project" down --scope integration --dry-run
m2t --worktree "$project" down --scope graphql --sandbox-id "$job" --dry-run
m2t --worktree "$project" down --dry-run
```

These are alternative previews. The last covers all owned tool, unit, integration and GraphQL environments in the worktree. Only repeat the approved selection without `--dry-run` and confirm interactively or explicitly pass `--yes` after authorization without a TTY. Keep the Git checkout, shared database service, dependencies and evidence. For E2E use its [own retirement command](https://github.com/rocker-code/m2t/wiki/E2E).

## Reset only what needs rebuilding

After diagnosis and authorization, `m2t reset --scope integration` (default) discards integration state including database and generated files. `m2t reset --scope graphql --sandbox-id "$job"` targets one functional job. Omit the token only for the default GraphQL sandbox. These destructive commands do not prompt. `m2t reset --scope vendor` forces the next dependency generation without deleting shared revisions or upgrading databases.

## Selected cleanup

Use exact summary IDs for inactive disposable project helpers or, on explicit request, the latest successful standalone integration search. Omit unrequested actions.

```sh
m2t --worktree "$project" gc selected --remove-exec "$exec_id" --stop-search "$run_id" --dry-run --json
# Only for approved eligible targets:
m2t --worktree "$project" gc selected --remove-exec "$exec_id" --stop-search "$run_id" --yes --json
```

Check each result. A new admission revokes the old search request. Stopping search keeps data for the next compatible test.

## Broader collection

Coordinate with all owners first. `m2t gc` can remove deleted-worktree instances and unused vendor caches; `m2t gc --idle 12h` also considers idle instances. These are destructive operations without a preview flag. Preserve shared Composer downloads. `m2t gc --runs-older-than 30d` separately prunes old terminal, unlocked run history without Docker cleanup. Never substitute broad collection for a refused selection.
