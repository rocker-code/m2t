# Runner image

The global CLI uses the installed revision's verified GHCR digest. A development checkout builds a source-keyed local image from `runner/Dockerfile`. An explicit `M2T_RUNNER_IMAGE` takes precedence at runtime. Use a compatible immutable image for reproducible tests. A new image can require new vendor preparation and GraphQL setup. Legacy standalone skill `:main` references may be stale.

## Release policy

Read the [operator setup and recovery guide](https://github.com/rocker-code/m2t/blob/main/docs/installation-global.md#release-operator-handoff) and [workflow](https://github.com/rocker-code/m2t/blob/main/.github/workflows/runner-image.yml). PR and main validation, fork events and manual rehearsal cannot authorize publication.

1. Audit admin-only upstream creation, immutable protected version tags, environments, permissions, pins and recovery controls. Retain legacy approval protections during migration. Enable `M2T_RELEASE_MODE=tag-v1` deliberately after setup. Routine publication needs no pasted approval code or additional reviewer.
2. An administrator creates a new protected `v<version>` tag on a reviewed commit. Use OCI-compatible SemVer without `+` metadata. `v0.3.0` is excluded. The serialized workflow checks tests, event, live tag, target, package, encrypted artifacts and OCI provenance before publishing matching immutable runner `:<version>` and `:sha-<short-sha>` and Minimum recipe tags.
3. The installed consumer must prove GraphQL search with the correct running digest before Release completion. Only eligible verified stable releases advance runner `:<major>.<minor>`, `:latest` and GitHub Latest. Newer channels stay intact. Prereleases require explicit selection. Search has no `latest`. Anonymous exact-version download and both digest pulls must succeed.
4. Recover in the original run. Before successful build retry the failed job. Afterwards preserve original artifacts and IDs: retry `publish` for missing images or rerun `prove-consumer` with dependents for later failures. Never rerun the entire successful build, move tags or overwrite conflicting bytes. Escalate missing evidence. Anonymous failure leaves delivery incomplete even after writes.

At the #98 check GitHub Latest `v0.2.2` lacked the installer assets. The [experimental CI pin](https://github.com/rocker-code/m2t/wiki/CI) demonstrates a separate prerelease path.
