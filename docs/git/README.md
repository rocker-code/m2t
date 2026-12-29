# Git in the M2T PHP environment

Run `m2t [--worktree <path>] git <subcommand> [args...]` with host Git and Docker. No host PHP or `m2t init` is required. Once Git runs, its output and status pass through. Commands act on the real checkout containing the current directory or selected path, including linked worktrees. Relative Git paths start at the selected subdirectory. Check the target before changing the index:

```sh
m2t --worktree ../my-worktree git status --porcelain
m2t --worktree ../my-worktree git diff
m2t --worktree ../my-worktree git add -- 'file with spaces.txt'
m2t --worktree ../my-worktree git diff --cached
```

`add` changes the selected worktree's index. `status`, `diff` and `add` require no `composer.json` and install no dependencies.

## Composer home

M2T mounts all of `~/.composer` read-only as `COMPOSER_HOME`. Only use trusted checkouts: project code can read that directory. M2T manages the writable cache separately. To change the mount, merge this into `.m2t/config.json` at the Git root:

```json
{
  "version": 1,
  "git": {
    "composer_home": "~/.config/composer"
  }
}
```

Select an existing readable directory by absolute path or `~/` prefix. Avoid symlinks, overlapping mounts, shell variables, the entire HOME and `.ssh`. If unavailable, check host permissions and spelling. M2T neither creates the directory nor falls back to another one.

## Commit with existing hooks

```sh
m2t --worktree ../my-worktree git commit -m 'Describe the change'
```

Git uses the selected checkout's hooks and index. For Composer projects M2T prepares and mounts vendor for hooks using the project's `composer.json` and `composer.lock`. Global Composer home supplies configuration and authentication only. Dependency downloads use a separate preparation container without push SSH files. Discovery checks the root then `src`; set `git.composer_dir` relative to the checkout for layouts such as `"backend/app"`.

Keep `core.hooksPath` accessible inside the checkout or mounted Git metadata. An inaccessible directory stops the commit before HEAD changes. Correct blocking hook failures before retrying. Use `-m` or `-F` for messages. Hooks requiring host-only paths, binaries, signing agents or nested M2T via host Docker are unsupported.

## Push over SSH

```sh
m2t --worktree ../my-worktree git push origin HEAD
```

Only direct `push` gets network access and the two read-only host SSH files in the Git runner. Use SSH remotes such as `git@server:project.git` or `ssh://git@server:2222/project.git`. Review `pre-push` before granting this access; a failing hook blocks publication. Defaults are `~/.ssh/id_rsa` and `~/.ssh/known_hosts`. For example:

```json
{
  "version": 1,
  "git": {
    "composer_home": "~/.config/composer",
    "composer_dir": "src",
    "ssh_identity": "~/.ssh/id_ed25519",
    "ssh_known_hosts": "~/.ssh/m2t_known_hosts"
  }
}
```

Use readable regular files with absolute or `~/` paths and an authorized key usable without prompts. Host SSH config, agents, passwords and proxies are unavailable. Include user, host and port in the URL as needed. For a host verification failure, confirm identity with the administrator and check the matching entry. M2T rejects unknown host keys and never updates `known_hosts`.
