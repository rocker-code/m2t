# Project initialization acceptance

Local checks on 2026-12-20 used disposable Git checkouts and private state.
The installer tests simulate GitHub and registry transport. The live scripts
then use the installed entry point, real Docker, a locally built runner,
the packaged OpenSearch Minimum image and the locked PHPUnit 10 fixture.
No consumer checkout or developer Composer credentials are needed.

## Reproduction

Build the candidate with `docker build -f runner/Dockerfile -t m2t-runner:dev .`.
Set `M2T_TEST_RUNNER_IMAGE` to that build and `M2T_TEST_SEARCH_DIGEST` to the
matching `ghcr.io/rocker-code/m2t-opensearch@sha256:…` reference. The live
checks require a Linux amd64 Docker server, `/tmp/opencode`, and access to
the public dependencies in `tests/fixtures/phpunit10/composer.lock`.

```sh
python3 -B tests/live/project_initialization.py
python3 -B tests/live/project_graphql.py
python3 -B tests/live/project_isolation.py
```

The integration bootstrap creates a small schema in the scoped MariaDB
database. The functional fixture supplies synthetic Magento command, indexer
and HTTP behavior. Its response reads the selected database through the
privately rendered environment. These checks exercise the host, runner,
services, reporting and recovery boundaries. They cannot establish that a
consumer's Magento installation, dump or search tests work.

## Regression checks

- In each of `src`, `.`, and `shop/web`, unit, integration and GraphQL
  each passed one PHPUnit case cold and one warm (18 direct passes).
  Each layout also passed two integration groups with one case per group.
  Resume verified the completed batch without changing its evidence.
  Source bytes, modes and modification times were unchanged. Unit and
  integration ran without the GraphQL template or dump.
- Two linked worktrees ran different sandbox IDs concurrently. Both
  reached their own database via `m2t.test`; neither account could select
  the peer or E2E database. Neither HTTP port was published or reachable
  via the shared database network. SIGINT produced exit 130 without stale
  JUnit. The next run restored the interrupted database, passed PHPUnit
  and retired only that sandbox. The peer retained its HTTP container and
  data and produced its own verified report. An E2E database and ownership
  control with the same job ID survived both teardowns. This did not run
  a full E2E Magento client.
- `tests/run.sh`: 466 Bats checks passed. Installer and workflow tests:
  61 passed. Benchmark tests: 18 passed. Strict OpenSpec validation passed.
- ShellCheck for the CLI, runner, distribution and live scripts passed.
  Workflow YAML and shell syntax, PHP syntax, Compose rendering, runner
  smoke, OpenSearch smoke and intentional archive checksum rejection passed.
- Snapshot isolation, GraphQL template rendering, phase classification and
  private DNS readiness passed. The grouped PHPUnit fixture verified case
  identities, counts, skips, filters and failures.
- The consumer-specific GraphQL selector appears in rejection and migration
  guidance. Historical evidence, legacy rejection fixtures and the independent
  E2E example retain their original identifiers. The internal `/app/src` mount
  is independent of the project's selected application.

The final layout matrix, recovery and smoke checks used local runner ID
`0752405cd02f`. The installed live fixtures used OpenSearch
Minimum `ghcr.io/rocker-code/m2t-opensearch@sha256:9593eebea1cb7c7965d82f8c7e3a13f342f2eaf4c70fc7108283280fbe615cc5`.

## Release evidence

**Blocked pending an authorized fixture.** No approved clean initialized
Magento revision was supplied. No full Magento installation, native product
search, hosted workflow, consumer performance measurement or release was
performed. The release workflow requires `M2T_FIXTURE_REPOSITORY` and
`M2T_FIXTURE_REVISION`. Verify the unchanged checkout, selection record,
native JUnit and exact released image digests before promotion. See
`docs/wiki/GraphQL.md` for approval and rollback.
