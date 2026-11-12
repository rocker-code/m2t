> Fontes preparadas para a Wiki; publicação e links remotos ainda não verificados.

# GraphQL functional sandbox (experimental, issue #9)

`m2t graphql` is separate from `m2t test`: it has a separate Compose project,
tmpfs database, Valkey, search, HTTP process and mutable snapshot. The source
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
bin/m2t --worktree /path/to/pinned-rancho down --scope graphql --sandbox-id "$M2T_SANDBOX_ID"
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
versioned installation fingerprint includes image, vendor, dump, template,
module registration, DI, schema, patches and config; source-only edits resync
and restart HTTP without reinstalling. A lost DB or partial marker triggers
rebuild; an interrupted or dirty test restores the installed baseline. HTTP
mutations are not necessarily undone by PHPUnit fixture transactions or
`TESTS_CLEANUP=enabled`. The baseline check covers the full database and a
bounded digest of the functional search indexes (documents, mappings and
settings); cache and sessions are flushed. On mismatch restoration and
reindexing are measured costs, not free reuse. Oversized indexes fail closed
rather than silently claiming hygiene. If recovery fails, reset the selected
functional sandbox.

Start with a focused test, then broaden. Separate vendor/service, snapshot,
Magento preparation, readiness and PHPUnit failures; a failing test preserves
PHPUnit's status, while zero tests fail explicitly. `--junit` and `--timings`
export reports to existing host directories even on failure where produced.
Both commands now print selection and stage start/result lines with elapsed seconds
to **stderr by default**, even when piped into a non-TTY CI log. For PHPUnit 10+
they also print live per-test start/outcome lines (without assertion values).
For example, these lines were captured from a cold, non-TTY Rancho GraphQL run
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

PHPUnit's native **stdout** retains progress, totals, duration, failure messages,
diffs and locations; `--junit`, `--timings` and exit codes remain unchanged. If
the per-test tracer cannot activate (including PHPUnit older than 10), one
`m2t: warning: per-test progress disabled (...)` line appears and tests still run
normally with stage progress. Upgrading the runner image changes its ID, so the
first run rebuilds the vendor cache and GraphQL installation once.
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
