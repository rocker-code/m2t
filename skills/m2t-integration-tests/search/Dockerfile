# OpenSearch Minimum is distributed upstream for Linux amd64.
FROM ubuntu:24.04@sha256:9a04f13b3f80ef056361e30868593b1cfd2279fe19e4081cb93a90bf56819d6a AS base
RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates curl \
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

FROM base
LABEL org.opencontainers.image.title="M2T OpenSearch Minimum" \
      org.opencontainers.image.version="3.10.0-m2t.1" \
      org.opencontainers.image.source="https://github.com/rocker-code/m2t" \
      org.opencontainers.image.licenses="Apache-2.0" \
      org.opencontainers.image.base.name="docker.io/library/ubuntu:24.04" \
      org.opencontainers.image.base.digest="sha256:9a04f13b3f80ef056361e30868593b1cfd2279fe19e4081cb93a90bf56819d6a" \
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
