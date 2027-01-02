---
name: m2t-integration-tests
description: Run Magento integration/unit tests, generic PHP tools, Git with PHP hooks or an agent-managed E2E Magento API with m2t. Tool/unit PHP environments persist with refreshed isolated invocation scratch; explicit --write/--git use authority-specific helpers. Integration, GraphQL and E2E retain separate mutable state.
license: MIT
compatibility: Linux host with Docker Engine and Docker Compose v2; m2t on PATH; host Git and Python 3. Suites and vendor-dependent exec use fixed Composer credentials; m2t git uses the configured global Composer home.
metadata:
  author: rocker-code
  version: "1.0"
---

# Magento 2 tests and PHP workflows with m2t

For first-time project configuration or setup troubleshooting, use
`m2t-setup` when installed. Respect a request for a single command.

Use `m2t` for unit, static, integration, REST, SOAP, guest MFTF and functional GraphQL tests, PHP tools,
Git hooks and E2E backend preparation. Worktrees isolate mutable test databases,
sandboxes and generated code. The MariaDB service and compatible immutable
vendor revisions may be shared. Suite execution keeps `vendor/`, `generated/`
and generated install configuration outside the host checkout.

## Private logs: summaries first

**Never start `-f` or `--follow` unless the user explicitly asks you to follow
the execution.** Permission to run tests or implement this feature does not
authorize follow. Never fill a wait with `tail -f`, repeated reads, polling
loops or streaming subprocesses. Wait for completion. Do not routinely open
complete successful logs.

- **Agent after failure:** `m2t logs <id> --tail 30` with the reported ID.
  Inspect only the relevant excerpt. Expand it only for a concrete diagnostic
  need. Protect unredacted output; it may contain secrets or control bytes.
- **Operator in another terminal:** `m2t logs -f`. Only this separate reader
  supports streaming. Ctrl+C stops the reader alone (exit 130).

`m2t logs` reads the last 100 lines locally by default. Without an ID it
selects the latest start in the current or selected worktree across `test`,
`graphql`, `unit`, `static`, `rest`, `soap` and `exec`. Unassociated history requires an ID. Keep the
producer's exit status: reading a partial log cannot prove a test outcome.

## Wait for a known execution

- Keep the execution ID and next expected event in the current task context.
  While that execution is known to be active, wait for the executor's native
  completion notification or do independent work. On automatic reactivation,
  resume the same wait for the same ID. Silence alone is not a sign of a stall.
  Do not repeat investigation, poll run/status, processes or systemd, send
  count-only updates, or launch the tests again.
- If the executor cannot notify you, use one supported bounded wait (for
  example, a foreground wait with an executor timeout). If it cannot wait,
  report the limitation and leave the result unresolved. Do not substitute
  sleep loops or model turns just to check progress.
- Use a point-in-time check for the same ID when the user asks for status,
  a reactivation has an unknown result, the execution fails, or there is a
  concrete sign of a stall. If it is still active, return to waiting.
- On completion, confirm the terminal result and original exit code for the
  same ID, and check applicable evidence integrity before reporting success.
  Active, incomplete, failed or unverified results do not establish success.

Use the evidence for the announced execution:

- **Standalone integration or GraphQL (`run-*`):** use
  `m2t runs show <id> --json` for a point-in-time check or to confirm the final
  state and original exit code. Use `m2t runs verify <id>` for terminal integrity.
- **Integration batch (`batch-*`, `m2t test --manifest`):** use
  `m2t batches show <id> --json` for a point-in-time check or terminal
  verification. `show` checks the batch record's integrity before returning
  JSON. Confirm the matching `batch_id`, `terminal: true`, `state: "passed"`
  and `exit_code: 0` before reporting success. The `show` process exit code
  describes the lookup, not the batch result. If the lookup fails, the result
  remains unverified. A verified child run does not establish the batch outcome.
- **Unit/static/exec:** use bounded executor results and
  private execution receipts, not `m2t.run` records.

## Initialize a test project

`unit`, `static`, `test` (including groups and resume) and `graphql` need `.m2t/config.json`.
On `project_not_initialized` (78), report the prerequisite unless you have
explicit permission to create project files. Only with that authorization,
use the installed `m2t init --json` in the intended project. This requires Docker
and consistent exact Magento metadata. It can download missing images or build
selected source candidates. It starts no services. For example:

```sh
m2t --worktree /path/to/worktree init --magento-root backend/magento --integration-config custom.xml --json
```

Omit `--magento-root` for automatic discovery. For `ambiguous_magento_root`,
ask which application to select. Roots include `src`, `.` and nested directories.
Use `--unit-config`, `--integration-config` and `--graphql-config` only for
reviewed XML filenames in the corresponding suite. First init records those names
directly. For authorized path changes edit the worktree's settings. For a single
unit or integration run use `--config`; GraphQL requires an exact settings match.

[Policy revision 2](compatibility.md) selects by base `2.4.7`, `2.4.8` or `2.4.9`,
including valid `-pN` patches. For example, `2.4.8-p4` selects `m248` and keeps
its exact pin. Suites resolve again after branch changes. On `unsupported_version`,
check the installed policy: 0.4.3 accepts only its fixture pins. Never change
project metadata to match a fixture or infer test success from profile selection.

Check `version:1`, `action:init`, `result:success` and `exit_code:0`. Inspect
`capabilities` for the requested suite: `configured` is a static check. Report
`missing` inputs and obtain approved synthetic fixtures; never invent a dump,
consult runtime credentials or claim tests passed from init. On failure check
`error_code`, `guidance`, `created` and `preserved` before retrying. Restore
a missing initialized template from version control to keep the same test key.

`runtime` is null before resolution. Otherwise inspect `magento`, `profile`
and verified image counts `pulled`, `built` and `reused`. Counts on failure
show partial progress. Fix Docker access or download errors and retry. For
`image_mismatch`, report the failed verification; never substitute a tag.

Review the only two generated files, `.m2t/config.json` and `.m2t/templates/env.php.template`,
for versioning across CI and worktrees. `created` lists new files and `preserved`
lists existing selected files. Magento's distribution sources are used directly
without copies under `dev/tests`. A missing dump leaves unit and integration
available when their own inputs are present. The fixed key is public test data.
Never print it or commit without permission. Repeating init preserves customizations.

## Before the first run

Run `m2t doctor` for read-only prerequisite observations, even outside Magento,
or `m2t --worktree /path/to/magento-worktree doctor` for project context.
Exit 0 means essential checks passed; 64 invalid arguments, 65 invalid explicit
worktree, 78 failed or inconclusive essential checks. Image not cached is only a
warning, not proof of bad registry credentials. Credential presence is not validity.
Doctor never builds, pulls, removes, tests or creates state; it does not prove
that a containerless volume is orphaned. Preserve ambiguous or active resources;
only the CLI reconciles proven exec-volume orphans on a later exec.

`resources` is global; `selected-resources` applies only when a Magento worktree
is selected. If an uncertainty can be ruled out for that worktree,
`selected-resources` can be `OK` while global `resources` is `UNKNOWN`. The
summary is still `FAIL` and the command exits 78. Stopped containers, free locks
and possible leftovers are observations, not proof of idleness or permission to
clean up.

A resource reference such as `instance-volume #2` is a report-local ordinal
within that inventory source, counting all rows in C-locale identity order,
not just findings. An instance-wide finding uses the lowest trustworthy
ordinal in the first available source: container, volume, then network.
A finding without an ordinal identifies a probe whose rows could not be trusted. Relay
the redacted reference, reason, and scope to a human/operator if manual diagnosis
is needed. Share the [human-operator-only lookup guide](https://github.com/rocker-code/m2t/blob/main/docs/wiki/Doctor-resources.md)
with the operator; agents must not run its commands, inspect Docker internals,
or manually remove resources. An ordinal is not a Docker selector or cleanup
authorization.

1. Use the globally installed `m2t` on PATH (`m2t --help`). If missing,
   diagnose PATH with `command -v m2t` and check `$HOME/.local/bin/m2t`.
   Suggest refreshing PATH and opening a new agent session. Never launch a
   bundled script or change the consumer checkout to recover the command.
   For setup, follow the [README](https://github.com/rocker-code/m2t/blob/main/README.md).
   Before either action, check for an existing installation. If present,
   confirm both paths resolve to `skills/m2t-integration-tests/scripts/m2t`
   under `${XDG_DATA_HOME:-$HOME/.local/share}/m2t/active`. Read `version` and `revision`
   from its `manifest.json`. Stop on shadowing, broken links, legacy installs or
   unknown versions and report the conflict with recovery guidance.
   Report an existing version without updating. If absent, ask permission before
   installing (`curl -fsSL https://m2t.run/install.sh | sh`). For an explicit
   update (`curl -fsSL https://m2t.run/update.sh | sh`), report the previous
   and final versions. Without `pipefail`, an empty download can return zero.
   Require success and a fresh `m2t: install complete` or `m2t: update complete`
   for this action, match version and revision to the active executable and
   expected release, then verify `m2t --help`. Project configuration and a
   first unit test are optional; ask before creating project files.
   Public installation and update are pending validation. Check GitHub Latest
   for an eligible stable package first. Never substitute a prerelease without
   an explicit request. If confirmation
   is missing, check availability and retry with the
   [verified download commands](https://github.com/rocker-code/m2t/blob/main/docs/installation-global.md)
   when authorized. Never update automatically. Report
   the failed stage and status for public package, runner or search failures;
   check network and release availability. Never ask for GitHub or
   GHCR credentials. Keep raw transfer responses private.
2. Catalog releases install and update without Docker or project discovery.
   Check `m2t --version` on these releases. Docker Engine and Compose v2 must
   work for execution and historical installers: `docker compose version`.
   Historical pins such as `0.3.0-rc.4` pull both images during setup.
   Catalog releases verify cached images and pull missing digests on use.
   Standalone `m2t exec -- php -v` defaults to just `php84` (PHP 8.4).
3. Vendor-dependent tests and `exec` require host Python 3 and a readable, valid JSON object
   at the executor's `$HOME/.composer/auth.json`, even on cache hits. If exit 70
   reports missing, unreadable or invalid credentials, ask the operator to configure
   that fixed path. Preserve exit 70 and keep the diagnostic in the private log.
   Never search other checkouts, inspect, print, copy or export
   credentials per invocation. Doctor presence is not validity. Exact unselected
   `m2t exec -- php -v` needs neither Composer authentication nor a project.

## Git with PHP hooks

Use the installed `m2t` on PATH and select the intended checkout with
`m2t --worktree /path/to/worktree git <subcommand> [args...]`.
See the [Git configuration guide](https://github.com/rocker-code/m2t/blob/main/docs/git/README.md).

- Inspect the checkout with `git status` and `git diff` through `m2t`.
- Use `m2t git add` and `m2t git commit` only when authorized to update
  the checkout or its index. Confirm the selected worktree first.
- `m2t git push` publishes refs to an SSH remote. Publication requires
  its own authorization; permission to stage or commit does not grant it.

Only claim success if Git succeeds. On a hook or configuration failure,
report the diagnostic and preserve the original result. Do not alter or
bypass hooks or retry via a hook-bypassing command. For missing or invalid SSH
inputs, point the operator to the documented `.m2t/config.json` fields.
Never read, print, copy or request private keys or Composer credentials.

## E2E Magento API for an independent client

Use the public `m2t` on PATH, the same absolute Git worktree (`$project`),
executor state and local host throughout. Even from a module, E2E reads only
the top-level `.m2t/config.json` for that worktree. An explicit `magento_root`
takes precedence over `src/`. E2E needs no `init`, PHPUnit or functional GraphQL fixtures.

| Worktree settings | Committed Magento application |
|---|---|
| File absent or `{"version":1}` | `src/` |
| `{"version":1,"magento_root":"."}` | Git root |
| `{"version":1,"magento_root":"shop/web"}` | `shop/web/` |

Keep `--worktree` pointed at the Git root in every example. Invalid settings
or a missing installation fail with `invalid_config` (78), without fallback.
Use a reviewed `.m2t/e2e/NAME/adapter.json` at the Git root.
Scenario paths such as `scenarios/catalog.php` start at the adapter directory.
`demo` uses `fresh`. In `dump` mode, both `docker/db/dump.sql`
and the template are Git-relative. A template inside Magento is
`src/app/etc/env.php.template`, `app/etc/env.php.template` or
`shop/web/app/etc/env.php.template` for the three layouts above.
Read the project’s adapter names and scenario keys. Use only approved synthetic
data. Never invent missing inputs, edit files to recover, inspect Docker, read
successful logs, expose the endpoint outside loopback or use global cleanup.
`up` requires configured Composer credentials even for compatible reuse.

```sh
m2t --worktree "$project" e2e up --adapter demo --sandbox-id "$id" --timeout 900 --json
m2t --worktree "$project" e2e seed --scenario catalog --sandbox-id "$id" --json
m2t --worktree "$project" e2e status --sandbox-id "$id" --json
m2t --worktree "$project" e2e reset --sandbox-id "$id" --json
m2t --worktree "$project" e2e down --sandbox-id "$id" --dry-run --json
m2t --worktree "$project" e2e down --sandbox-id "$id" --yes --json
```

These are individual actions. Choose a unique ID for a new run. `up` waits
for the host probe. Check process exit 0, `version:1`, `exit_code:0`, correct
action, adapter and sandbox_id, `result:ok`, `state:ready` and both URLs before
passing `graphql_url` or `base_url` as data to the consumer's executor.
Report its outcome separately. Seed once when required. Hand off the exact
worktree and ID. On resume use **one** `e2e status` by ID: reuse ready data
without reseeding, leave preparing to the owner, and treat stopped as absent.
Compatible up retains mutations. Reset only with discard authorization, then
seed again if needed. Preview and confirm down only for a finished, owned ID.

On timeout, failed state, missing URLs or any error, withhold both URLs.
Report the exit status, `error_code` and English `guidance`. Never poll or
retry blindly. For `invalid_config` (78), ask the owner to check the top-level
settings and application. For `unexpected` (78), `busy` (73) or `ownership`
(78), preserve busy or ambiguous targets and escalate to the operator.

Changing `magento_root` leaves the original ID and data in place. On
`incompatible` (78), the owner can restore the original selection for reuse.
For the new selection, use a fresh ID, for example:

```sh
m2t --worktree "$project" e2e up --adapter demo --sandbox-id suite-b --json
```

Never use `reset` to switch applications. It discards changes within the same
installation. A failed seed/reset needs authorized reset with a verified
baseline or exact retirement. For retirement, preview the **original** ID:

```sh
m2t --worktree "$project" e2e down --sandbox-id suite-a --dry-run --json
```

`preview` can accompany an input error (`incompatible` or `invalid_config`).
Check the worktree, ID, containers and database. The preview grants no consent.
Only after explicit authorization for that verified target, retire it with
`m2t --worktree "$project" e2e down --sandbox-id suite-a --yes --json`.
Confirm `stopped`. See the [adapter contract](https://github.com/rocker-code/m2t/wiki/E2E).

## Running tests

### Generic PHP tools (no Magento installation)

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
appears on stderr. `exec` does not create an `m2t runs` test record. The
[PHP tools reference](https://github.com/rocker-code/m2t/wiki/PHP-tools-and-hooks)
has more examples; the access and isolation rules needed to operate offline
are in this skill. Never give `--write --git`
to a tool without explicitly accepting project and repository edits.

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

### Magento static check

After `m2t init`, check one Magento-relative PHP file (up to 2 MiB):

```bash
m2t --worktree "$root" static --testsuite "PHP Coding Standard Verification" app/code/Magento/Store/Model/StoreDimensionProvider.php
```

The shown suite is the default. Select an exact compatible renamed suite
if needed. Require `dev/tests/static/phpunit.xml.dist`, native bootstrap,
locked PHPUnit, PHPCS autoload and configured extensions. Static shares
Unit's service-free lock and treats current contents as added in scratch.
Report only `Magento\Test\Php\LiveCodeTest::testStrictTypes` (one case,
one assertion). Use `--junit` only with a new private file outside the
worktree. Preserve exit 1 and the named file on a verified violation.
For setup failures check dependencies and `m2t logs <execution-id>` privately.
Do not inject violations in the user's checkout.

### Guest Functional tests

```text
m2t [--worktree <root>] functional <target> [--junit <new-host-file>]
```

Use Linux amd64 Docker with Compose v2, `m2t init`, Composer preflight,
locked MFTF, Codeception and WebDriver packages, and the tracked GraphQL
install configuration, dump and template. Only this suite pulls the pinned
browser. Run the supplied search, product click and visible SKU check:

```sh
m2t --worktree "$root" functional M2tStorefrontProductTest
```

Or select one literal `app/code/<Vendor>/<Module>/Test/Mftf/Test/*Test.xml`
relative to the Magento root. Match the ASCII name to the basename and use
literal descriptive annotations, root-relative `amOnPage`, `click`, then
selector-scoped `see`, each with a unique step key. Use server-rendered guest
pages. Omit login details, hooks, interpolation, custom endpoints and proxies.
Keep raw logs private. Use a new external path for sanitized JUnit. On failure
inspect `m2t logs <execution-id> --tail 30`; check the exact worktree and job
before retrying cleanup. Preserve conflicting resources for investigation.

### Native SOAP tests

```text
m2t [--worktree <root>] soap <test-path> [--filter <method>] [--resource <acl-id>] [--junit <new-host-file>]
```

```sh
m2t --worktree "$root" soap dev/tests/api-functional/testsuite/Magento/Customer/Api/GroupRepositoryTest.php --filter testCreateGroupSoap --resource Magento_Customer::group
```

After `m2t init`, check the tracked `dev/tests/api-functional/phpunit_soap.xml.dist`,
`framework/bootstrap.php`, matching v1 `graphql` installation config, synthetic dump
and template, locked tools and PHP SOAP. Use reviewed code and a tenant without
existing integration credentials. Select one included Magento-relative `*Test.php`
in the suite or a module's `Test/Api/`. Use a literal method including datasets.
Default to no protected access; grant only one required leaf. Never supply tokens
or endpoints. Check the uncached local WSDL and permission for schema failures,
the sandbox endpoint for transport errors and the named test for assertion failures.
Require verified counts, exit zero and disposal. Use a new JUnit file outside the
worktree. Keep `m2t logs <id> --tail 30` private. If interrupted, preview only the
reported job with `down --scope graphql --sandbox-id <job> --dry-run` on the same
worktree and verify ownership and inactivity before confirming cleanup.

### Native REST tests

```sh
m2t --worktree "$root" rest dev/tests/api-functional/testsuite/Magento/Customer/Api/GroupRepositoryTest.php --filter testCreateGroupDuplicateGroupRest --resource Magento_Customer::group
```

After `m2t init`, verify tracked `dev/tests/api-functional/phpunit_rest.xml.dist`,
native `framework/bootstrap.php`, locked tools and matching v1 `graphql`
install config, synthetic dump and template. Use reviewed code only. Select one
included Magento-relative `*Test.php` in the suite or a module's `Test/Api/`.
The optional literal method includes datasets. Grant at most one required leaf;
omit `--resource` for no protected access. Never broaden a grant on retry.
Require verified counts, exit zero and completed disposal. Use a fresh private
`--junit` file outside the checkout. Preserve native failures and consult the
`rest-…` execution receipt and bounded private logs to diagnose assertions or
missing evidence. For interrupted cleanup, preview only the reported job and
verify ownership and inactivity before confirming removal.

### Magento unit tests

Use `m2t unit app/code/Vendor/Module/Test/Unit/MyTest.php` or
`m2t --worktree /path/to/worktree unit --config phpunit.xml.dist
--junit /tmp/unit.xml app/code/Vendor/Module/Test/Unit --filter testMethod`.
Paths are relative to `magento_root`; the default config is
`dev/tests/unit/phpunit.xml.dist`. Use `--config` for a reviewed alternative
relative to that directory, e.g. the stock XML above if it exists.
No host PHP/Composer or integration services are needed. Unit reuses its own
service-free PHP runtime, separate from tool/application mutable workspaces.
Every invocation receives current source in writable `/app` scratch and a
read-only installed vendor. Only the short-lived source-copy helper mounts
`/src`; the persistent test process has no host source, Git, HOME, credential or
Docker-socket mount. Known runtime-secret files are excluded from `/app`,
and Composer credentials reach only the isolated builder. This still is not
a security sandbox for untrusted project code.

Image, vendor hit/build, snapshot, PHPUnit output, duration/status and cleanup
are retained in a private host log and receipt under
`$XDG_STATE_HOME/m2t/executions/<id>/`. The caller sees a bounded result.
A zero-test/skipped-only selection exits 64,
not success; actual PHPUnit failure status is preserved. A host JUnit is written
only with `--junit`, including on failure if PHPUnit produced it. Unit runs are
not in `m2t runs` v1. Normal exit/Ctrl-C discards invocation scratch but keeps
the runtime and installed dependencies. SIGKILL can leave a detached attributed
process: the next invocation reconciles only its exact token under workspace
locking. Unknown liveness blocks reuse instead of killing the container.
Preserve ambiguous state and escalate to a human/operator; read-only diagnostics
do not authorize manual deletion.

The worktree and Git index are never written; however, keep the checkout stable
during the snapshot for reproducible evidence. Keep the permission, credential
and `/src` visibility limits described above; see
[daily use](https://github.com/rocker-code/m2t/wiki/Daily-use) for further details.

### Integration tests

Run from any directory in the initialized Git project. Test paths start at
`magento_root`, including when Magento lives in `.` or `backend/magento`.

```sh
m2t test app/code/Vendor/Module/Test/Integration                       # one module
m2t test app/code/Vendor/Module/Test/Integration --filter SomeTest      # one class or method
m2t test 'app/code/Vendor/*/Test/Integration'                           # glob, quoted
m2t test --junit /tmp/report.xml app/code/Vendor/Module/Test/Integration
m2t --worktree /path/to/other/worktree test app/code/...                # target another worktree
```

- Supported PHPUnit options go to PHPUnit unchanged, including option values such as
  `--filter X` or `--group slow`.
- `integration.phpunit` defaults to `phpunit.xml.dist`. Override it with
  `--config <file>` relative to `dev/tests/integration`. The installation
  template defaults to `etc/install-config-mysql.php.dist` under that suite.
- By default, stderr returns a bounded result or error; selection, stage details,
  PHPUnit 10+ `Test Started` / outcome events and native PHPUnit diagnostics
  (including diffs and totals) remain in the private host log, not caller output.
  `--junit`, `--timings` and exit codes retain their contracts. Tracer warnings
  also remain in that log; the suite still runs.
- Typical PHPUnit exits are 0 pass, 1 failures and 2 errors. Also check for
  m2t's own codes below. A different runner image can require a new vendor revision.
  GraphQL rechecks application phases against the selected inputs and backing state.
- Prefer focused runs (a module directory plus `--filter`). When diagnosing a
  preparation failure, check a limited excerpt for reuse or recovery guidance.
- The first run may pull/build the image, prepare vendor and boot services.
  The caller may see a bounded stage transition, not live preparation or test
  progress. Keep the announced run ID and [wait for completion](#wait-for-a-known-execution).
  Do not infer a hang, reinstall the skill or reset state merely because cold
  setup is quiet or slow. Use a limited log excerpt if needed after failure.
- Edits to the worktree are always picked up: each run tests a fresh snapshot of it.
- A whole-suite run in one process can need more than the default 4G of PHP memory. If it dies
  with `Allowed memory size ... exhausted`, rerun with `M2T_PHP_MEMORY_LIMIT=6G` (or `-1`), or
  split the run by module.

## Integration batches

For a project-authored explicit selection, use `m2t test --manifest manifest.json` and
`m2t batches show <id> --json`. Read [batches.md](batches.md) before writing a
manifest or using explicit `--resume <id>`: exact file partition, global filters,
private evidence, conservative equivalence and recovery apply. The project owns
risk selection and full-suite policy; reported files/skips are not proof that
all methods or the full suite passed. Files start at `magento_root`. Manifest
`config` overrides the same integration XML for every child. Start a new batch
after changing project settings. GraphQL grouping is not supported.

## Durable run evidence

Every validated standalone integration or GraphQL invocation announces
`m2t: run <id>` before preparation and keeps private host history in `$XDG_STATE_HOME/m2t/runs` (default
`~/.local/state/m2t/runs`). Output, timings and attributable JUnit are captured
without report flags; explicit `--junit`/`--timings` keep their existing exports.
The functional status, locking, readiness and GraphQL restoration/quarantine
remain authoritative; failed capture cannot be reported as a verified success.
Do not read complete successful logs routinely. On failure, inspect the relevant
log section and widen only as necessary. `runs show/verify/export` retain their
existing v1 schemas and opt-in log export. Data explicitly requested from a
separate command (such as SQL result rows) is not operational output.

Shell timing uses civil time (not monotonic), full nanoseconds explicitly truncated
to milliseconds. Backwards TSV intervals stay signed; unreadable clocks produce
`invalid` and a generic warning. Benchmark validation rejects both; the bounded
result uses `duration unavailable` without changing the functional status. UTC keeps
`.mmmZ`. Run telemetry failures never fabricate publication; queries instead fail
with 1 if their required verification clock is unavailable. Batch evidence is
mandatory: initial failure launches no child; unavailable final evidence yields
69 absent an earlier child error or applicable interruption. Prior evidence is
retained, not newly verified success. No old measurement is automatically certified.

- Correlate with repeatable `--tag workflow_run=wf-example --tag issue=12 --tag stage=apply`.
  Only these keys and bounded safe identifiers are accepted; never pass secrets.
- Query `m2t runs [--json] [--limit N] [--tag issue=12]` or `m2t runs show <id> --json`.
  `m2t.run` schema version 1 reports state, phase, original exit, UTC observation
  time/source, code identity, selection, environment, counts and artifact integrity.
  Ignore additive fields; state/type/meaning changes require a new schema version.
- `preparing`/`running` require the original live CLI plus its lifetime lock.
  `detached` requires the attributed live runner ID/SID/start identity; neither
  state promises PHPUnit itself is still executing. Orphan locks/PID reuse are
  not proof. `incomplete` is non-terminal unknown, re-verifiable later, not success.
  Only witnessed CLI exit yields passed (0), interrupted (130), or failed (other).
  Passing JUnit counts never override a GraphQL restore failure or earlier error.
- `m2t runs fingerprint [--json] [--run <id>]` honors `--worktree`. Identity covers
  staged, tracked and nonignored untracked bytes without writing Git/index, excludes
  exactly the delivered snapshot runtime catalog, but includes templates/config/dump.
  Ignored-but-copied inputs yield unavailable without names/contents. Before/after
  snapshot/execution differences yield ambiguous. A transient A→B→A edit may escape
  detection: use a stable/immutable checkout. Only newly declared exact report outputs
  are excluded; preexisting inputs remain monitored. `--run` replays the recorded
  kind and exclusions; without it, fingerprint uses the integration scope.
- `m2t runs export <id> <new-or-empty-dir>` makes a private portable bundle with
  sanitized local-only paths and relative artifacts. Logs **and JUnit are sensitive,
  unredacted and excluded by default**. Explicit `--include-logs`/`--include-reports`
  warn; review all content, including private metadata, before sharing.
  `m2t runs verify <id|dir>` checks `run.json` first and every included artifact
  against `SHA256SUMS` (0 intact, 1 missing/mismatch); active/incomplete records
  cannot pass completed integrity verification. Checksums do not prove authenticity,
  trusted origin or test sufficiency. No Composer auth values/paths or arbitrary
  secret environment/selection values belong in metadata. Modes: dirs 0700/files 0600.
- `down`, `reset` and ordinary `gc` retain records. Only explicit
  `m2t gc --runs-older-than 30d` prunes old terminal unlocked history, never an active,
  detached or incomplete record. There is no automatic history deletion.

## Exit codes and what to do

| Code | Meaning | Action |
| --- | --- | --- |
| 0 | tests passed | Confirm the terminal result and applicable evidence integrity before reporting success. |
| 1 | test failures | If PHPUnit ran, inspect the relevant section of the indicated private log and fix code or tests; preserve the original status. |
| 2 | PHPUnit error/exception | If PHPUnit ran, inspect the relevant section of the indicated private log; distinguish test/bootstrap error from preparation failure. |
| 64 | invalid arguments | Check paths relative to `magento_root` and quote globs. |
| 65 | not a Magento worktree | `cd` into the worktree or pass `--worktree <path>`. |
| 69 | service readiness failed (or Docker was lost during readiness) | m2t already restarts only the current instance's AMQP once for the identified cookie `eacces` failure and proves readiness again. Do not blindly retry. Read the redacted state/healthcheck/log diagnostics, cause and attempted action; correct a persistent service or Docker failure before a new run. |
| 70 | vendor build failed | Missing credentials (ask the user, see above) or Composer failure: consult the indicated private log on demand, not caller output. |
| 73 | instance busy (`--no-wait`) | Another run in this worktree is in progress. Wait or retry without `--no-wait`. |
| 76 | platform mismatch | The lock needs a PHP version or extension the runner lacks. Report it; do not edit the lock to work around it. |
| 78 | configuration error | Docker or Compose missing, daemon unreachable, or a bad `M2T_*` value. |
| 130 | interrupted | Preserve the bounded result and accessible private log (which may be partial or unavailable); diagnose state before another run. |

Errors before PHPUnit mean no test passed: retain the actual code, stage and
accessible absolute host log path (or explicit log-unavailable indication), and
never call a partial log complete. Codes 64–78 are M2T errors, not proof of a
test failure or pass; inspect the reported stage to determine whether PHPUnit ran.
Do not routinely open complete successful logs or request verbose/live output
from execution commands.

## Instance housekeeping

### Asynchronous delivery cleanup

Collect the original project root and `exec-…` IDs from bounded summaries of
disposable project helpers (`--write`, `--git` or interactive). Only on explicit
request to release search memory, include the latest successful standalone
integration `run-…` ID from its summary. Skip persistent executions, project-free
preflight, batches, GraphQL and E2E. Dispatch a closeout subagent **only after
confirmed delivery** and only for a nonempty, fixed list of IDs and actions.
Let the main queue continue without waiting for the worker.

From anywhere, preview with the original root. Omit unrequested actions. Repeat
selectors only for distinct IDs. Confirm only authorized eligible actions from
the preview; if none qualify, stop there.

```sh
m2t --worktree "$project" gc selected --remove-exec "$exec_id" --stop-search "$run_id" --dry-run --json
m2t --worktree "$project" gc selected --remove-exec "$exec_id" --stop-search "$run_id" --yes --json
```

Record the worker exit and each `id`, `action`, `status`, `reason` in closeout,
including preview refusals. `would_remove` and `would_stop` are predictions;
`removed`, `stopped`, `absent` and `already_stopped` resolve targets. A missing
callback or output, `preserved` or `failed` stays unresolved. Exit 73 means
busy only; 78 takes precedence for unsafe evidence or failure. Keep test and
delivery outcomes separate. Diagnose and retry the same selection; never
substitute a newer ID, infer targets from logs or containers, escalate to
general GC, teardown, pruning or manual Docker changes, or delete a checkout.
Another admission revokes the earlier search request. The next compatible
`m2t test` resumes stopped integration search with its original backing.

### Persistent environments

The canonical project (Git common directory or non-Git Composer root), canonical
worktree, scope and optional GraphQL job identify an environment. Check the
installed command contract first. Select the intended worktree explicitly;
neither the latest run nor a basename proves ownership. An explicit
`--composer-dir packages/tool` works outside Git without changing project owner.

Invocation scratch and access grants are temporary. Preserve shared resources,
other jobs, historical evidence and the Git checkout. Never edit private
ownership records. See the [lifecycle guide](https://github.com/rocker-code/m2t/wiki/Persistent-environments).

### Direct sandbox SQL

`m2t db:sql 'SELECT COUNT(*) FROM catalog_product_entity'` reads the existing
worktree integration database; `m2t --worktree /path/to/worktree db:sql --scope
graphql --sandbox-id job-1 'SELECT 1'` selects an existing functional token.
Without the token, GraphQL uses its default functional instance. Use
`m2t db:sql < query.sql` for sensitive SQL (argv may enter shell history).
MariaDB XML includes the query in the `statement` attribute of stdout; stdin
does not hide that requested output. Protect or redirect stdout accordingly.
One literal argument or non-interactive stdin is required, never both.
Results are MariaDB XML result sets on stdout (SQL NULL has `xsi:nil="true"`,
distinct from text `NULL`); bounded operational status alone is on stderr.
Caller SQL uses only the selected environment's existing database-scoped account,
never root or an administrative fallback. On v2 shared MariaDB, a separate
isolated ephemeral helper performs only fixed trusted read-only metadata
verification of private catalog/full ownership/authentication/grants/quiescence;
no caller SQL enters it or receives its credentials/configuration/catalog data.
Missing/conflicting or pending state refuses SQL without startup, provisioning,
repair, reconciliation or grant changes. Admission and the selected scope lock
remain held through verification, execution and accounting. `--no-wait` returns
busy status 73. Read-only status/doctor observations are not this SQL admission.
Failed SQL returns the client's status without echoing raw diagnostics or
retaining a SQL log; earlier DML/DDL may persist. Integration reset may discard
manual changes. GraphQL SQL marks READY state DIRTY *before* sending even
SELECT, so normal `m2t graphql` verification/recovery is required afterwards.

```sh
m2t status          # every instance: running/stopped/busy, last run, vendor key, orphaned
m2t reset           # discard this worktree's database, sandbox, generated code, test modules
m2t down --dry-run  # v2: exact worktree-wide preview, no startup/provisioning/deletion
m2t down --yes      # v2: explicitly authorized worktree-wide cleanup; never Git removal
m2t gc              # potentially removes deleted-worktree instances and unused vendor caches
m2t gc --idle 12h   # potentially removes idle instances; operator-approved housekeeping only
```

- After timeout/interruption or a possible orphan, inspect the bounded result
  and indicated private log on demand,
  read-only `m2t doctor` and `m2t status` for the selected checkout; consult
  the [evidence for the announced ID](#wait-for-a-known-execution). Only a subsequent
  exec may reconcile proven exec volumes. Separate pre-run failures from test
  failures; preserve original logs and status, never claim tests ran on error.
- Use scoped `m2t reset`/`m2t down` only when a broken selected instance is
  evidenced and state discard is authorized. Coordinate teardown with the
  worktree owner; never remove another worker's instance or shared cache.
- For a v2 CLI, down without a scope includes tool/unit/integration/GraphQL
  environments of that worktree; `--scope graphql --sandbox-id <token>` narrows
  cleanup to one functional job. Automation must pass `--yes`; interactive
  use previews and asks for consent. Consent never bypasses locks, provenance
  or liveness checks, including another UID's processes.
- Preserve pending deletion records on failure. Down never starts a stopped
  shared MariaDB to finish deletion; correct its availability and retry the
  same selection. Never delete host ownership files to force reuse. Keep the
  shared service/volume/network, dependency caches and historical evidence.
- Legacy-to-v2 transition requires previewed, explicitly confirmed cleanup of
  idle legacy resources, not adoption of tmpfs data. For rollback, preserve v2
  infrastructure/catalog state and never run an older MariaDB against its volume.
- Memory use varies by workload. Coordinate optional `m2t gc`
  with owners; never use it as a timeout/orphan recovery action or discard busy
  instances belonging to another run.

## Rules

- Do not run the project's own `bin/test/integration` or `vendor/bin/phpunit` against a shared
  development stack in parallel with other agents; use `m2t test` instead.
- Do not create or edit `dev/tests/integration/etc/install-config-mysql.php`, `vendor`
  or `generated` under the Magento root: m2t generates its configuration inside the instance and
  ignores those files.
- Do not run `composer install` in the worktree for m2t's sake; m2t builds and shares vendor.
- Pass test paths relative to the configured Magento root.
- If a test passes in CI but fails under m2t, compare the relevant private log and
  diagnostics first. Reset only for a proven broken sandbox with authorized
  state discard; otherwise report the difference without weakening the test.
# Functional GraphQL tests

Use `m2t graphql app/code/Vendor/Module/Test/ApiFunctional/GraphQl/AddToCartTest.php`
with optional `--filter`, `--junit`, `--timings` and a unique CI `--sandbox-id`.
Remove GraphQL `--adapter` and unset `M2T_GRAPHQL_ADAPTER`. Preserve the
independent `e2e up --adapter NAME` flow and its loopback handoff.
`capabilities.graphql.configured` reports static availability. Verify tracked
`.m2t/config.json`, suite XML, installation source, synthetic dump and
template with its compatible fixed test key. Never supply production data or keys.
Defaults under `dev/tests/api-functional` are `phpunit_graphql.xml.dist` and
`config/install-config-mysql.php.dist`. For a reviewed custom XML use
`m2t init --graphql-config custom.xml --json` on authorized first setup.
`selection.config` names the source. Leave the stock URL placeholder intact. The private
`http://m2t.test:8080/` origin requires no host edits. Confirm successful
execution, positive executable test counts and successful hygiene.
See the [GraphQL reference](https://github.com/rocker-code/m2t/wiki/GraphQL)
for sandbox preparation, safe cleanup, diagnostics and the published-image
delivery gate; keep the essential selection and cleanup limits in this skill.
`m2t test`
remains the integration command; its reset default has not changed.

V2 tracks baseline, setup/patches, DI/signatures and index validity separately.
Ordinary method-body/test edits refresh source without install/import/upgrade,
full compilation or full reindex solely for that edit. Constructor/DI changes
refresh generated state; module/schema/new patches affect only the selected
application database. A changed already-applied patch or incomplete upgrade
requires explicit scoped reset/recovery guidance, not blind retries. An
unsupported integration in-place upgrade similarly refuses reuse and requests
`reset --scope integration`; never substitute manual shared-server SQL.

Selected PHPUnit templates retain bootstrap/suites/filter behavior. Effective
XML/install configuration is generated in private `/m2t/etc`, outside source;
relative paths resolve from the original template directory. Receipts live in
the environment's durable state and verify inputs/dependencies/backing state,
not container ID. Regenerating transient config is not a database reinstall.
GraphQL DIRTY/HTTP fixture hygiene remains separate from installed-phase reuse;
when diagnosing a failure, check the relevant invalidation/reuse reason in a
limited excerpt. A READY marker alone cannot establish reuse.

### Search used by persistent test commands

Run `m2t test` and `m2t graphql` as usual. M2T prepares a dedicated OpenSearch
Minimum 3.10.0 node on Linux amd64 Docker servers, with two CPUs and equal
128 MiB heaps. `M2T_SEARCH_HEAP` sets both heaps on a fresh selection. Unset
obsolete `M2T_SEARCH_IMAGE` and `M2T_SEARCH_PROFILE`. Minimum does not include
the Security plugin or other Full plugins; a Magento extension requiring
one of them cannot use this sandbox.

An incompatible or unverifiable search sandbox is preserved. Use a fresh
worktree or GraphQL token, or preview the exact disposable selection with
`down --scope integration --dry-run` or
`down --scope graphql --sandbox-id <token> --dry-run` (omit the token for
the proven default job). Confirm ownership and quiescence before the
corresponding confirmed `down` or explicit scoped `reset`; both discard
exclusive data, including the database. Once a Minimum release is verified,
apply that preview and confirmed `down` to each verified, inactive managed
Full selection, retaining uncertain or busy selections. Unit and exec do
not provision search.
