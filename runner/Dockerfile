# m2t runner: PHP 8.4 CLI with Magento extensions, Composer 2, the MariaDB
# client and rsync for the per-run worktree snapshot.
FROM php:8.4-cli-bookworm

COPY --from=mlocati/php-extension-installer:2 /usr/bin/install-php-extensions /usr/local/bin/
COPY --from=composer:2 /usr/bin/composer /usr/local/bin/composer

# Redis 6.4 adds a phpser prompt. Keep the installer's answers aligned with the downloaded release.
RUN install-php-extensions \
        bcmath ctype curl dom fileinfo ftp gd iconv intl mbstring openssl pcntl pdo_mysql \
        simplexml soap sockets sodium xsl zip xmlwriter redis-6.4.0 opcache \
    && apt-get update \
    && apt-get install -y --no-install-recommends mariadb-client procps rsync git openssh-client unzip tini curl \
    && rm -rf /var/lib/apt/lists/*

COPY runner/php/m2t.ini /usr/local/etc/php/conf.d/zz-m2t.ini
COPY runner/php/m2t-opcache-blacklist.txt /usr/local/etc/php/m2t-opcache-blacklist.txt

# Every volume mount target exists here, owned by m2t: Docker seeds a new named volume with the
# ownership of the image path it is mounted on, so instance and vendor volumes start writable.
ARG M2T_UID=10001
RUN groupadd --gid "$M2T_UID" m2t \
    && useradd --uid "$M2T_UID" --gid m2t --home-dir /home/m2t --create-home --shell /bin/bash m2t \
    && mkdir -p /build /m2t/etc /m2t/out /m2t/state /m2t/vendor-out /home/m2t/.composer/cache \
        /app/src/vendor /app/src/generated /app/src/app/code/Magento \
        /app/src/dev/tests/integration/tmp /app/src/dev/tests/unit/tmp /app/src/var \
    && chown -R m2t:m2t /app /build /m2t /home/m2t/.composer

COPY --chmod=0755 runner/bin/ /m2t/bin/
COPY LICENSE NOTICE /m2t/
COPY skills/m2t-integration-tests/scripts/lib/common.sh /m2t/lib/common.sh
COPY runner/php/m2t-live-progress.php /m2t/lib/m2t-live-progress.php
COPY runner/php/m2t-php-memory.php /m2t/lib/m2t-php-memory.php
COPY runner/php/m2t-test-memory.php /m2t/lib/m2t-test-memory.php

ENV M2T_OPCACHE_CLI=1 \
    PATH=/m2t/bin:$PATH \
    COMPOSER_HOME=/home/m2t/.composer \
    COMPOSER_CACHE_DIR=/home/m2t/.composer/cache

USER m2t
WORKDIR /app
ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["sleep", "infinity"]
