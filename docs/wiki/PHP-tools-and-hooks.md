# PHP tools and hooks

## Generic PHP tools (no Magento installation)

Start with `m2t exec -- php -v` for a runner-only smoke. Only exact
`m2t exec -- php -v` without supplied `--worktree`, `--composer-dir`,
`--write`, `--git` or `--require-coverage-driver` runs runner-only, including
outside a Composer project. It skips source/vendor/Git/auth mounts and project
resolution, but still checks Docker, reconciles proven old orphans and uses an
invocation receipt/lock, container ID verification and safe cleanup. Empty
supplied selectors do not qualify. Image startup may still take time; stage
details and skipped phases are logged privately without a time guarantee.
Silence between bounded stage transitions is not evidence of a hang.
`m2t exec -- composer validate` and `m2t exec --git -- vendor/bin/grumphp run`
run argv literally in the selected Composer directory. Use `m2t --worktree /path/to/project exec --composer-dir
packages/tool -- php -v` for a custom layout; root and `src/` are inferred.
No PHP/Composer on the host or Magento services are needed. Use an explicit
`sh -c` argv only when shell syntax is really intended.

`exec` cleans verified-owned disposable volumes on catchable termination and
attempts a bounded orphan recovery on the next run against the same Docker
daemon and XDG state directory. It preserves caches, active/referenced resources
and legacy or ambiguous volumes. Report preserved ambiguous resources to a
human/operator; agents must not inspect Docker internals or manually remove
containers, volumes or shared caches.

By default, a persistent PHP runtime uses freshly copied writable invocation
scratch with no Git metadata, host source mount or host vendor. Tool edits and
HOME/tmp scratch are discarded before reuse. `--write` explicitly binds the selected project under your UID/GID;
project secrets and files are readable/writable by the tool. `--git` explicitly
grants Git context (including linked gitdir/common-dir), read-only without
`--write`, writable only with both flags. No host HOME, auth file or Docker socket
is mounted. Only vendor **preparation** receives configured Composer auth;
`--write`, `--git` and interactive TTY run in invocation-specific helpers:
their authority is never left mounted in the persistent runtime. Catchable
interruption stops attributed invocation processes, not the runtime. A proven
orphan token may be reconciled on reuse; unknown process/helper liveness blocks
the workspace with 73, preserving resources for operator diagnosis.
Shared vendor stays read-only. V2 reuses one compatible installed revision across
exec/unit/integration/GraphQL, including Magento plugins. Recognized inputs and
local path-package content/targets invalidate it; opaque script/plugin inputs
are worktree-scoped and require `m2t --worktree /path/to/project reset --scope vendor`
when custom inputs change. That refresh does not reset databases or run setup
upgrade just for a tool. Reuse does not claim fresh-install equivalence or a
current remote audit; an independent audit is a separate authorized operation.
With no lock, dependency preparation is skipped. These are access
limits, **not** a security sandbox for untrusted project tools. Stages and native
tool output are retained in a private host log under
`$XDG_STATE_HOME/m2t/executions/<id>/output.log`; only a bounded result or error
appears on stderr. `exec` does not create an `m2t runs` test record. Never grant `--write --git` without explicit permission for both.

## Git and managed hooks

`exec --git` exposes Git context to a tool. `m2t git` runs on the real checkout with existing hooks, the configured read-only Composer home and SSH files only for direct push. Review the [Git guide](https://github.com/rocker-code/m2t/blob/main/docs/git/README.md) before committing or publishing.

For an opt-in GrumPHP pre-commit gate, run `m2t hooks install` in the consumer
Git checkout (`--composer-dir src` if applicable); then use ordinary `git commit`.
Use `m2t hooks install --shared` when linked worktrees exist, even from the
primary checkout: their default hook slot is shared. An existing pre-commit or
configured `core.hooksPath` requires manual composition with
`m2t --worktree "$(git rev-parse --show-toplevel)" exec --git -- vendor/bin/grumphp run`;
setup never overwrites/chains it. Remove only
an unchanged managed hook with `m2t hooks uninstall` (`--shared` for linked
worktrees, including from the primary checkout). `--write` permits consumer-owned
Git/project edits, but m2t never
stages or selects a fixer. For coverage-dependent gates opt into
`--require-coverage-driver` and supply `M2T_RUNNER_IMAGE` with enabled Xdebug
coverage mode or PCOV: the stock image lacks both and no task is disabled.
Tool streams/progress are captured, not streamed, in hooks and CI. Inspect the
private log on failure; do not interpret the bounded result as the tool's output.

## Custom PCOV image

The runtime omits compilers, PHP headers and `install-php-extensions`. Match architecture, distribution and PHP ABI (8.4 CLI, NTS, Bookworm) in a separate build stage:

```dockerfile
ARG RUNNER_IMAGE
FROM php:8.4-cli-bookworm AS coverage
COPY --from=mlocati/php-extension-installer:2 /usr/bin/install-php-extensions /usr/local/bin/
RUN install-php-extensions pcov \
    && cp "$(php-config --extension-dir)/pcov.so" /pcov.so \
    && printf 'extension=/usr/local/lib/php/pcov.so\npcov.enabled=1\n' > /pcov.ini
FROM ${RUNNER_IMAGE}
COPY --from=coverage /pcov.so /usr/local/lib/php/pcov.so
COPY --from=coverage /pcov.ini /usr/local/etc/php/conf.d/zz-pcov.ini
```

Save as `Dockerfile.pcov`, set `$runner` to a compatible image and build without sending project files. Export the override in the hook environment too:

```sh
docker build --build-arg RUNNER_IMAGE="$runner" -t my-runner:pcov - < Dockerfile.pcov
export M2T_RUNNER_IMAGE=my-runner:pcov
docker run --rm "$M2T_RUNNER_IMAGE" php --ri pcov
m2t exec --require-coverage-driver -- php -v
```

Rebuild when changing runner. Preflight checks the driver only. Review dependencies, licenses and notices before redistribution.
