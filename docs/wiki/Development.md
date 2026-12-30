# Development

`bin/m2t` links to `skills/m2t-integration-tests/scripts/m2t`. Host commands live in `scripts/lib/` under the skill and Compose templates in `scripts/compose/`. See `runner/` for the image and `/m2t/bin` scripts, `tests/` for checks and `openspec/` for contracts.

From a trusted checkout on Linux amd64 with Docker:

```sh
tests/run.sh tests/cli/lock.bats
tests/run.sh
tests/image-smoke.sh m2t-runner:dev
bash tests/compose-config.sh m2t-runner:dev
docker build --platform linux/amd64 -t m2t-opensearch:ci skills/m2t-integration-tests/search
tests/search-image-smoke.sh m2t-opensearch:ci
tests/search-image-smoke.sh --checksum-failure
```

`tests/run.sh` builds the runner and test images before running selected or full Bats suites. See [contributing](https://github.com/rocker-code/m2t/blob/main/CONTRIBUTING.md) for installer and site tests. For optional live checks use disposable reviewed fixtures with separate resources and authorized access. Review each script's prerequisites. `tests/live/` includes `graphql-amqp.sh`, `graphql-adapter.sh`, `graphql-inputs.sh`, `graphql-state.sh`, `graphql-sync.sh`, `vendor-build.sh` and `no-credentials.sh`. Keep credentials and diagnostics private.

PR validation is read-only. Rehearse release delivery with **Simulate release delivery** using simulated writes. Neither rehearsal nor merge publishes a [runner image](https://github.com/rocker-code/m2t/wiki/Runner-image).

## Project Governance

Start with [Vision and Mission](https://github.com/rocker-code/m2t/wiki/Vision-and-Mission), [Engineering Principles](https://github.com/rocker-code/m2t/wiki/Engineering-Principles) and [Product Scope](https://github.com/rocker-code/m2t/wiki/Product-Scope). Follow the [milestones](https://github.com/rocker-code/m2t/milestones) for planned work. A milestone does not promise a release.

Review changes to `docs/wiki/` in a pull request. Preserve principle IDs and explain affected contracts and verification. After merge, follow the [publication procedure](https://github.com/rocker-code/m2t/blob/main/docs/wiki-publication.md) with separate authorization. Reconcile remote changes, preserve redirects and verify links from Home at the published revision.

Use the [decision index](https://github.com/rocker-code/m2t/blob/main/docs/adr/README.md) for durable choices. For a wording fix, check links and confirm behavior stays unchanged. For a cache change, compare cold and warm times on the same fixture, invalidate changed inputs, interrupt preparation and confirm isolated recovery.
