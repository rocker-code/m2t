# Test image: the runner image plus bats-core. Runner tests run here natively; host CLI tests
# run here too, against a stubbed `docker`, with the same GNU coreutils/util-linux as Linux hosts.
ARG RUNNER_IMAGE=m2t-runner:dev
FROM bats/bats:1.14.0 AS bats
FROM ${RUNNER_IMAGE}
USER root
RUN apt-get update && apt-get install -y --no-install-recommends python3 \
    && rm -rf /var/lib/apt/lists/*
COPY --from=bats /opt/bats /opt/bats
RUN ln -s /opt/bats/bin/bats /usr/local/bin/bats
# tests/runner/snapshot.bats runs m2t-vendor-build against a fixture at its fixed /src mount.
RUN mkdir -p /src && chown m2t:m2t /src
USER m2t
WORKDIR /code
HEALTHCHECK CMD bats --version && python3 --version && php --version
