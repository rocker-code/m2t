# GraphQL functional sandbox (experimental, issue #9)

> V2 transition (#45): use a matching candidate/version; published-image delivery
> and lifecycle migration are separate verification gates.

`m2t graphql` is separate from `m2t test`: it has a separate Compose project,
logical durable database/account on the owned shared MariaDB, Valkey, search,
HTTP process and mutable snapshot. The source
checkout is bind-mounted read-only; PHP and Composer run in the image. The
first supported adapter is explicit (`--adapter rancho`); other projects must
provide a reviewed adapter rather than reuse Rancho's database or credentials.

```bash
docker build -f /path/to/m2t/runner/Dockerfile -t m2t-runner:issue9 /path/to/m2t
export M2T_RUNNER_IMAGE=m2t-runner:issue9 # before publication, build from this checkout's runner/Dockerfile
export M2T_SANDBOX_ID="${GITHUB_RUN_ID:-local}-${GITHUB_JOB:-graphql}-${GITHUB_RUN_ATTEMPT:-1}"
bin/m2t --worktree /path/to/pinned-rancho graphql --adapter rancho \
  --sandbox-id "$M2T_SANDBOX_ID" \
  --junit /tmp/graphql.xml --timings /tmp/graphql.tsv \
  app/code/Rancho/Club/Test/ApiFunctional/GraphQl/PointsExclusiveAddToCartTest.php
bin/m2t --worktree /path/to/pinned-rancho reset --scope graphql --sandbox-id "$M2T_SANDBOX_ID"
bin/m2t --worktree /path/to/pinned-rancho down --scope graphql --sandbox-id "$M2T_SANDBOX_ID" --yes
```

Use the **same** token for the command and its cleanup; use distinct run/job/attempt
tokens on persistent runners even when the checkout path is identical. Omit
`--sandbox-id` for one local sandbox per worktree. `reset` without `--scope`
still resets integration only. `status` includes labeled functional resources;
`gc` skips locked instances. The functional HTTP server has an internal
`magento.test:8080` DNS alias on an internal-only Docker network and publishes
no host port or outbound route to external services. No `/etc/hosts`
edit, host PHP or Composer is required. Docker Engine and Compose v2 are required.

The Rancho adapter accepts only the committed test dump, env template,
API-functional install-config `.dist` and `phpunit-rancho-graphql.xml.dist`.
It renders a fixed test-only crypt key and service addresses inside the
snapshot, never copying the checkout's `env.php` or generated install config.
Its key matches Rancho's CI test dump; never use it for real credentials. A
versioned phase model separates baseline, module/schema/patch upgrade, DI and
index validity. Ordinary method/test edits resync and restart HTTP without
install, source-dump import, setup upgrade, full DI compile or full reindex.
Constructor/signature or DI changes refresh generated state; a new module/patch
upgrades only this database. Changed already-applied patches and incomplete
upgrade attempts require scoped reset guidance, not blind retries.
Effective PHPUnit/install configs live in private `/m2t/etc`, preserving source
templates and original relative paths. Lost/inconsistent backing state prevents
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
m2t --worktree /path/to/pinned-rancho reset --scope graphql --sandbox-id "$M2T_SANDBOX_ID"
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
For example, these log lines were captured from a cold, non-TTY Rancho GraphQL run
(elapsed times vary by machine):

```text
m2t: GraphQL tests (adapter rancho, config phpunit-rancho-graphql.xml.dist) | selection: app/code/Rancho/Club/Test/ApiFunctional/GraphQl/PointsExclusiveAddToCartTest.php
m2t: services: started
m2t: services: done in 107.6s
m2t: preparation: started
m2t: source dump import: started
m2t: source dump import: done in 1.4s
m2t: preparation: done in 254.1s
m2t: PHPUnit: started
Test Started (Rancho\Club\Test\ApiFunctional\GraphQl\PointsExclusiveAddToCartTest::testAddProductsToCartRejectsPointsExclusiveProduct)
Test Passed (Rancho\Club\Test\ApiFunctional\GraphQl\PointsExclusiveAddToCartTest::testAddProductsToCartRejectsPointsExclusiveProduct)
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
Inspect `m2t status`, `docker compose -p <instance> -f
skills/m2t-integration-tests/scripts/compose/graphql.yaml logs http db search`
for readiness errors; use `reset --scope graphql` for an invalid installation
and `down --scope graphql` for a full teardown. Neither removes vendor caches.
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
For abrupt CI runner loss, `m2t status` identifies labeled instances and
`m2t gc --idle 0s` removes idle instances after checking locks (and prunes
unused vendor entries, by its existing policy). Prefer job-scoped `down` when
retaining compatible shared vendor caches is important.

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
fixed Rancho commit and accepts published image digests exclusively from
`ghcr.io/rocker-code/m2t-runner`. Update the pinned Rancho commit through a
reviewed change, not a dispatch input. Pre-merge candidate testing is local;
dispatch the hosted consumer from `main` after merge and publication.
An existing shared Composer download volume can speed up a new vendor build:
a fresh sandbox and vendor volume are not proof of an uncached network run.
Report that cache separately. Hosted cancellation finalizers are best effort;
an abruptly lost persistent runner needs the documented status/gc recovery.
