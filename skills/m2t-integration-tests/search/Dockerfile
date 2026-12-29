# OpenSearch Minimum is distributed upstream for Linux amd64.
FROM ubuntu:24.04@sha256:2cdbdced2e493da98397988c0b9d4da21e8d4e4294a9bda51ee17d2df95e246a AS base
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl libc-bin libc6 login passwd \
    && dpkg --compare-versions "$(dpkg-query -W -f='${Version}' libc6)" ge 2.39-0ubuntu8.13 \
    && dpkg --compare-versions "$(dpkg-query -W -f='${Version}' libc-bin)" ge 2.39-0ubuntu8.13 \
    && dpkg --compare-versions "$(dpkg-query -W -f='${Version}' login)" ge 1:4.13+dfsg1-4ubuntu3.4 \
    && dpkg --compare-versions "$(dpkg-query -W -f='${Version}' passwd)" ge 1:4.13+dfsg1-4ubuntu3.4 \
    && rm -rf /var/lib/apt/lists/*

FROM base AS download
WORKDIR /download
RUN curl -fSL --retry 3 --proto '=https' \
        -o opensearch-min-3.10.0-linux-x64.tar.gz \
        https://artifacts.opensearch.org/releases/core/opensearch/3.10.0/opensearch-min-3.10.0-linux-x64.tar.gz
COPY archive.sha512 .
COPY opensearch.yml .
RUN sha512sum --strict --check archive.sha512 \
    && mkdir /opensearch \
    && tar --extract --gzip --file opensearch-min-3.10.0-linux-x64.tar.gz \
        --directory /opensearch --strip-components=1 --no-same-owner \
    && sed -i '/^-Xm[sx]/d' /opensearch/config/jvm.options \
    && cp opensearch.yml /opensearch/config/opensearch.yml

# Follow OpenSearch #23529 for transport-grpc only.
RUN set -eu; \
    cd /opensearch/modules/transport-grpc; \
    replace_jar() { \
        artifact=$1; original=$1-$2.jar; version=$3; checksum=$4; \
        replacement=$artifact-$version.jar; \
        set -- "$artifact"-*.jar; \
        if [ "$#" -ne 1 ] || [ "$1" != "$original" ] || [ ! -f "$original" ]; then \
            echo "Expected only $original" >&2; exit 1; \
        fi; \
        curl -fsSL --retry 3 --proto '=https' -o "$replacement" \
            "https://repo.maven.apache.org/maven2/com/google/guava/$artifact/$version/$replacement"; \
        printf '%s  %s\n' "$checksum" "$replacement" | sha256sum --strict --check -; \
        rm "$original"; \
    }; \
    replace_jar guava 33.2.1-jre 33.8.0-jre 97b79ec3f2c0a6313a0c2df51ce1abdf8907e6531803467b81efcaaf99b35161; \
    replace_jar failureaccess 1.0.2 1.0.3 cbfc3906b19b8f55dd7cfd6dfe0aa4532e834250d7f080bd8d211a3e246b59cb

FROM base
LABEL org.opencontainers.image.title="M2T OpenSearch Minimum" \
      org.opencontainers.image.version="3.10.0-m2t.2" \
      org.opencontainers.image.source="https://github.com/rocker-code/m2t" \
      org.opencontainers.image.licenses="Apache-2.0" \
      org.opencontainers.image.base.name="docker.io/library/ubuntu:24.04" \
      org.opencontainers.image.base.digest="sha256:2cdbdced2e493da98397988c0b9d4da21e8d4e4294a9bda51ee17d2df95e246a" \
      m2t.kind="opensearch-minimum" \
      m2t.opensearch.upstream.version="3.10.0" \
      m2t.opensearch.upstream.sha512="aa20d9807dbec847c2be6295451609c5aafd41f1e8693367df6bc17904888813acb58b5bbe7f2ff9e8122cf0c4f9ec22fe89addc4501485c1a0af771c6d3634a"
RUN groupadd --gid 10001 opensearch \
    && useradd --uid 10001 --gid opensearch --no-create-home --home-dir /usr/share/opensearch opensearch
COPY --from=download /opensearch/ /usr/share/opensearch/
WORKDIR /usr/share/opensearch
RUN mkdir -p data logs \
    && chown -R opensearch:opensearch config data logs
ENV OPENSEARCH_JAVA_OPTS="-Xms128m -Xmx128m -XX:ActiveProcessorCount=2"
USER 10001:10001
EXPOSE 9200
HEALTHCHECK --interval=3s --timeout=5s --start-period=10s --retries=60 \
    CMD ["curl", "-fsS", "http://localhost:9200/_cluster/health?wait_for_status=yellow&timeout=2s"]
ENTRYPOINT ["./bin/opensearch"]
