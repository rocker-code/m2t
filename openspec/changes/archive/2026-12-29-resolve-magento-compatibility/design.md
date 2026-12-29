# Design

## Context

`project.py` already selects and confines the application. `image.sh` and the release package currently identify a single installed runner. Selecting a target must leave that operational path intact.

## Goals / Non-Goals

**Goals:** One offline host resolver and validated policy for later consumers. **Non-goals:** A dependency solver, user overrides, new init behavior, image selection at execution time or expanded support claims.

## Decisions

### Frozen source inputs

The three delivered stores each declare `magento/magento2ce` with the exact root version below. Their locks have no product package. Selection uses the existing v1 `magento_root` only; directory suffixes, dumps and templates carry no version authority. Review matched root PHP and lock platform constraints, locked PHPUnit and restore evidence. Public upstream sources: [p10](https://github.com/magento/magento2/tree/72561bf80652f57cc642a03e2c9a51d74a285b14), [p5](https://github.com/magento/magento2/tree/870a22c63d9d9b68fa3297962e2d5d5841115814), [base](https://github.com/magento/magento2/tree/755e34dd689021c5165db9d35ecff74f7dc51527).

| Exact coverage | Profile | PHP allowed (minor) | Locked PHPUnit | Restore PHP | Target runner | DB | Cache |
|---|---|---|---|---|---|---|---|
| 2.4.7-p10 | m247 | 8.1–8.3 | 9.6.15 | 8.3.36 | php83 | mariadb118 | valkey81 |
| 2.4.8-p5 | m248 | 8.2–8.4 | 10.5.45 | 8.4.27 | php84 | mariadb118 | valkey81 |
| 2.4.9 | m249 | 8.3–8.5 | 12.5.14 | 8.4.27 | php85 | mariadb123 | valkey9 |

Follow [Adobe on-premises requirements](https://experienceleague.adobe.com/en/docs/commerce-operations/installation-guide/system-requirements) for build targets: share MariaDB 11.8 and Valkey 8.1 where supported; use 12.3 and 9 for 2.4.9. Share Composer CLI 2.10, OpenSearch 3 and RabbitMQ 4.3 across all rows. PHPUnit remains project-owned. Exact sets avoid extrapolating across service changes such as p9 to p10.

Restores used Composer 2.10.3 with upstream freshness warnings, MariaDB 11.4.13, OpenSearch 3.10.0 and Valkey 8.1.12. Platform checks and reindex passed; RabbitMQ 3.13.7 availability did not prove delivery. Target combinations still need downstream proof. Preserve current PHP 8.4 and database defaults; never rewrite locks or skip platform checks.

### Resolution boundary

Place the host helper and JSON policy beside `scripts/lib/project.py` in the skill. Reuse discovery and safe regular-file reads with duplicate-key rejection and a size bound checked against real locks. Read the matrix relative to trusted installed code. Avoid shell parsing, project imports and external tools. Use exact version sets with distinct fixture pins, typed variant inventories and unique profile IDs. Validate all rows and references before lookup. Bump integer revision on policy changes and schema for incompatible format changes.

Prefer exact product locks, reconciling both editions and any recognized source version. Without locked products accept a recognized source version or exact root product requirement. Check all relevant `require` constraints against the candidate; never derive a pin by intersecting ranges with coverage. Compare numeric components including patch numbers (base precedes p1). Support exact pins, inequalities, conjunctions, alternatives, wildcards, caret and tilde ranges with documented bounds; reject unhandled syntax explicitly. Ignore unrelated application versions. Reject malformed documents before conflicts, missing exact evidence or unsupported coverage.

Example internal success (all fields required, no nulls):

`{"schema":1,"revision":1,"magento":"2.4.7-p10","profile":"m247","runner":"php83","services":{"db":"mariadb118","search":"opensearch3","amqp":"rabbitmq43","cache":"valkey81"}}`

Use the existing problem convention for failures (nonempty string code and guidance only, no profile), e.g. `conflicting_version`: “Check product requirements in composer.json against composer.lock.” Preserve discovery errors. See spec for other codes. Retry after correcting inputs or restoring reviewed package data.

### Distribution

Validate exact tagged policy bytes in `scripts/package_release.py` before archive output. Include resources in `scripts/distribution.py` modes and regenerate bootstrap scripts through `scripts/render-bootstrap.py`. Keep release digests in release metadata. Avoid importing unverified package code during bootstrap. Test the extracted archive independently of checkout imports.

## Risks / Trade-offs

- Narrow coverage rejects plausible neighbors → document exact boundaries and require evidence for expansion.
- New inventory can break old archive verification → exercise existing installer compatibility tests and preserve supported historical inventories without allowing incomplete new packages.

## Migration Plan

Ship additive resources first. Publish the implemented contract on #138 before #139 or other consumers integrate. Keep replacement activation gated on downstream proof. Roll back by restoring the prior complete package; no project migration.
