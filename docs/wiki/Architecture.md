# Architecture

The integration Compose template is `skills/m2t-integration-tests/scripts/compose/instance.yaml`. Typical runner mounts:

```text
/src                                 read-only host source
/app                                 per-instance refreshed snapshot
/app/src/vendor                      read-only installed v2 revision
/app/src/generated                   generated volume
/app/src/app/code/Magento            testmodules volume
/app/src/dev/tests/integration/tmp   sandbox volume
/app/src/var                         var volume
/m2t/state                           phase state
/m2t/etc, /m2t/out                   private tmpfs for configuration and reports
```

* Compose project `m2t-v2-<digest24>` uses full private identity. Application labels include `m2t.instance`, `m2t.worktree`, `m2t.environment`; the runner adds `m2t.vendor-key`. Shared MariaDB resources lack `m2t.instance`. The runner uses PHP 8.4 CLI, Composer 2, MariaDB client and rsync as `m2t` (UID 10001).
* Snapshot refresh excludes runtime files and mounted paths and removes stale copies. Installation configuration in `/m2t/etc` derives from project inputs with sandbox database, search and AMQP connections. The integration prepend sets `TESTS_INSTALL_CONFIG_FILE` before XML processing.
* A private sanitized copy supplies dependency builds without host vendor. The complete revision digest covers manifest, lock, Composer directory, immutable runner, preparer/options, autoload inputs and local packages. Opaque scripts/plugins bind reuse to a worktree. Safe links are materialized and inputs rechecked. Locks protect builders and users. Private receipt and `.m2t-complete-v2.json` must agree. Legacy downloads can feed a private cache without proving compatibility.
* Shared durable MariaDB uses internal networking without host SQL ports. Only ephemeral administrative helpers receive server credentials. GraphQL has its own HTTP process and mutable services. Unit and PHP tools run without application services. Read-only status and doctor do not start the stack.

See [identity and lifecycle](https://github.com/rocker-code/m2t/wiki/Persistent-environments).

Describe the affected ownership and recovery boundaries when reviewing a design. See [Engineering Principles](https://github.com/rocker-code/m2t/wiki/Engineering-Principles) and [Product Scope](https://github.com/rocker-code/m2t/wiki/Product-Scope).
