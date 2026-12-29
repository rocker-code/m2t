# GraphQL functional sandbox

Use a matching CLI and runner. Remove GraphQL `--adapter` (exit 64) and unset
`M2T_GRAPHQL_ADAPTER` (exit 78). E2E keeps `e2e up --adapter NAME`, its own
manifest, scenario and loopback URL. See [E2E](https://github.com/rocker-code/m2t/wiki/E2E).

`m2t graphql` is separate from `m2t test`: it has a separate Compose project,
logical durable database/account on the owned shared MariaDB, Valkey, search,
HTTP process and mutable snapshot. The source
checkout is bind-mounted read-only; PHP and Composer run in the image.

1. With permission to create files, run `m2t init --json`. The field
   `capabilities.graphql.configured` reports static availability. Check `missing`.
   Initialization never generates a database dump.
2. Review the only two generated files, `.m2t/config.json` and
   `.m2t/templates/env.php.template`. With permission, version both alongside
   a synthetic `db/dump.sql` and the selected Magento sources, by default
   `phpunit_graphql.xml.dist` and `config/install-config-mysql.php.dist` under `dev/tests/api-functional`.
   The dump and template paths start at the project root; the suite starts at
   `magento_root`. All selected inputs must be tracked. `--config` must match
   `graphql.phpunit`. Use `init --graphql-config custom.xml` on first setup or
   edit `graphql.phpunit` with authorization. For a custom dump, set `graphql.dump`
   to its relative path. Missing GraphQL fixtures leave unit and integration independent.
3. Share the fixed test key through the versioned template. Encrypted fixture
   data requires a compatible synthetic key. Restore the reviewed template if
   lost. Never substitute a production key, customer dump or development `env.php`.
4. Run a focused selection. Only a successful execution with positive executable
   test counts and successful hygiene proves the selected tests passed.

```bash
export M2T_SANDBOX_ID="${GITHUB_RUN_ID:-local}-${GITHUB_JOB:-graphql}-${GITHUB_RUN_ATTEMPT:-1}"
m2t --worktree /path/to/pinned-project graphql \
  --sandbox-id "$M2T_SANDBOX_ID" \
  --junit /tmp/graphql.xml --timings /tmp/graphql.tsv \
  app/code/Vendor/Module/Test/ApiFunctional/GraphQl/AddToCartTest.php
m2t --worktree /path/to/pinned-project down --scope graphql --sandbox-id "$M2T_SANDBOX_ID" --dry-run
```

Use the **same** token for the command and its cleanup; use distinct run/job/attempt
tokens on persistent runners even when the checkout path is identical. Omit
`--sandbox-id` for one local sandbox per worktree. `reset` without `--scope`
still resets integration only. `status` includes labeled functional resources;
`gc` skips locked instances. The functional HTTP server has an internal
`http://m2t.test:8080/` origin on an internal-only Docker network and publishes
no host port or outbound route to external services. No `/etc/hosts`
edit, host PHP or Composer is required. Docker Engine and Compose v2 are required.

The runner preserves the template key and renders scoped service addresses
inside the snapshot. It excludes the checkout's `env.php` and generated install config. A
versioned phase model separates baseline, module/schema/patch upgrade, DI and
index validity. Ordinary method/test edits resync and restart HTTP without
install, source-dump import, setup upgrade, full DI compile or full reindex.
Constructor/signature or DI changes refresh generated state; a new module/patch
upgrades only this database. Changed already-applied patches and incomplete
upgrade attempts require scoped reset guidance, not blind retries.
The stock `http://magento.url` placeholder and omitted settings are supported.
The runner verifies the private URL, installation and cleanup policy, global
config directory and private `/m2t/etc/install-functional.php` reference in the
effective XML before preparation. The original suite files and relative path
semantics are preserved. Selecting a different XML alone reuses the installed
baseline. Lost/inconsistent backing state prevents
false reuse; an interrupted or dirty test restores the installed baseline. HTTP
mutations are not necessarily undone by PHPUnit fixture transactions or
`TESTS_CLEANUP=enabled`. The baseline check covers the full database and a
bounded digest of the functional search indexes (documents, mappings and
settings); cache and sessions are flushed. On mismatch restoration and
reindexing are measured costs, not free reuse. Oversized indexes fail closed
rather than silently claiming hygiene. If recovery fails, reset the selected
functional sandbox. GraphQL sets supported catalog, stock and search fixture
indexers to Update on Save (realtime) before materializing the baseline. It
leaves scheduled-only exporters, including `sales_order_data_exporter`, alone.
Reuse and recovery verify the mode policy along with the database and search.
A baseline from before this policy, incompatible evidence or an interrupted
index mode transition requires an explicit reset of the selected sandbox:

```bash
m2t --worktree /path/to/pinned-project reset --scope graphql --sandbox-id "$M2T_SANDBOX_ID"
```

Use the same checkout and token as the failed run (omit `--sandbox-id` only if
the run omitted it), then rerun the original selection. This leaves integration
and other GraphQL tokens alone.

Start with a focused test, then broaden. Separate vendor/service, snapshot,
Magento preparation, readiness and PHPUnit failures; a failing test preserves
PHPUnit's status, while zero tests fail explicitly. `--junit` and `--timings`
export reports to existing host directories even on failure where produced.
Both commands retain selection and stage start/result lines with elapsed seconds
in the private host log, including in non-TTY CI runs. For PHPUnit 10+, available
per-test start/outcome lines (without assertion values) also remain in that log.
These anonymized log lines illustrate a cold, non-TTY GraphQL run
(elapsed times vary by machine):

```text
m2t: GraphQL tests (config phpunit_graphql.xml.dist) | selection: app/code/Vendor/Module/Test/ApiFunctional/GraphQl/AddToCartTest.php
m2t: services: started
m2t: services: done in 107.6s
m2t: preparation: started
m2t: source dump import: started
m2t: source dump import: done in 1.4s
m2t: preparation: done in 254.1s
m2t: PHPUnit: started
Test Started (Vendor\Module\Test\ApiFunctional\GraphQl\AddToCartTest::testAddProductToCart)
Test Passed (Vendor\Module\Test\ApiFunctional\GraphQl\AddToCartTest::testAddProductToCart)
m2t: PHPUnit: done in 17.4s
m2t: data hygiene: started
m2t: data hygiene: done in 23.9s
```

These sample lines are retained in the private host `output.log`, not streamed
to the caller. Native PHPUnit output in that log includes totals, failure
messages, diffs and locations; `--junit`, `--timings` and exit codes remain
unchanged. If the per-test tracer cannot activate (including PHPUnit older
than 10), its warning remains in the log and tests still run. Upgrading the
runner image changes its ID, so compatible dependency/application phases are
rechecked. It does not force a source-dump import solely for a new container ID.
For readiness errors inspect `m2t status`, `m2t doctor` and a bounded
`m2t logs <id> --tail 30` excerpt. Only with discard authorization, use
`reset --scope graphql` for an invalid installation or `down --scope graphql`
for teardown. Include the same `--sandbox-id` when selected. Preview teardown
with `--dry-run`, then confirm (`--yes` without a TTY). Both preserve vendor caches.
Both functional and integration AMQP initialize a private test-only Erlang cookie
before dropping privileges (GraphQL on tmpfs, integration on its existing data
volume). Both commands recover **only** an identified cookie `eacces` failure
when AMQP is the sole failed service, with one scoped restart under the job lock
and a second full readiness proof. Persistent or unrelated service/Magento failures
are not retried. A failed readiness reports redacted per-service diagnostics;
`m2t test` also identifies services, snapshot, preparation or PHPUnit failure
without changing the original exit status.
Before synchronizing, the runner must stop any interrupted preparation or
PHPUnit session. Functional synchronization removes stale Magento test modules
left by interrupted fixture deployment; integration keeps its existing test
module exclusion. If stopping the old session fails, synchronization refuses
to proceed instead of replacing files still in use.
After abrupt CI runner loss, confirm ownership and inactivity with the operator.
Prefer previewed job-scoped teardown. Broad idle collection can affect other
instances and prune unused vendor entries.

Pre-merge proof must use a candidate image built from the exact Dockerfile;
the published-image consumer gate remains pending until the merged SHA is
published and retested by immutable digest. Do not claim delivery based on a
mutable `:main` tag or only a local candidate image. See the opt-in CI example
under `.github/workflows/`: its first run is cold for a disposable identity,
and its second run repeats the identical selection with the validated warm
installation. Both JUnits, phase TSVs and logs are uploaded before scoped
cleanup. A persistent runner may reuse the image/vendor cache across jobs, but
different job identities never share the installed database or HTTP state.
For secret safety, the example only runs from reviewed `main`, checks out a
fixed consumer commit and accepts published image digests exclusively from
`ghcr.io/rocker-code/m2t-runner`. Update the pinned consumer commit through a
reviewed change, not a dispatch input. Pre-merge candidate testing is local;
dispatch the hosted consumer from `main` after merge and publication.
An existing shared Composer download volume can speed up a new vendor build:
a fresh sandbox and vendor volume are not proof of an uncached network run.
Report that cache separately. Hosted cancellation finalizers are best effort;
an abruptly lost persistent runner needs the scoped recovery above.

### Fixture approval and rollback

The example requires repository variables `M2T_FIXTURE_REPOSITORY`
(`owner/repository`) and `M2T_FIXTURE_REVISION` (a reviewed 40-character commit SHA).
Without an image input it builds a candidate from main. The separate release
smoke uses `rocker-code/m2t-magento-fixture`, the `release-consumer` secret
`M2T_FIXTURE_REVISION` and repository variable `M2T_FIXTURE_DIGEST` as described
in the [release guide](https://github.com/rocker-code/m2t/blob/main/docs/installation-global.md#release-operator-handoff).
Use an authorized, clean, initialized checkout with tracked GraphQL inputs,
`composer.lock` and Magento's `ProductSearchTest.php` with a passing `testSearch`
selection. The release check never initializes or repairs the fixture. It checks
the revision and cleanliness before and after execution, then verifies the
recorded XML, null adapter, JUnit and image identities. Missing approval or
failed proof blocks promotion. The benchmark uses `M2T_BENCHMARK_REPOSITORY`
and the separate SHA in `tests/benchmark/budget.json`; only its disposable
clone receives initialization and instrumentation.

For rollback, restore the previous consumer revision and matching CLI and
runner together. Keep project files and run history. Check the affected scope
and sandbox ID before any reset; avoid reusing an incompatible installation.
