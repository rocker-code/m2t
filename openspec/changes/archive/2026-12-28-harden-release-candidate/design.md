# Design

## Context

Baseline `f7f2fa067845ec54751512c747dab88bb3201aef`. The private review of run `52148155251`, attempt 1, concerns earlier bytes. It found build dependencies in the runner, empty runner statement subjects despite OCI links, and gaps in component review and source delivery. See `proposal.md` for scope. `openspec/specs/global-distribution` and `sandbox-search-runtime` govern; the older unfinished private bootstrap change is unrelated.

## Goals / Non-Goals

**Goals:** Reduce the shipped dependency set, keep PHP and search behavior stable, and let an operator verify a proposed composition offline from the existing evidence.

**Non-Goals:** A general-purpose PHP SDK, a new scanner policy or trust service, automating legal judgments, changing the bootstrap inventory or approving any candidate. No change to test selection, workflow permissions, release triggers, credentials or CI topology.

## Decisions

### R — Build PHP extensions separately

Use the official PHP 8.4 CLI Bookworm stage and current extension installer for the current module list (including PhpRedis 6.4.0). Use a fresh compatible Debian Bookworm slim runtime stage. Purging build packages in a later PHP layer still distributes their bytes; copying the whole builder filesystem also carries development files.

- Copy only PHP CLI, required runtime modules, configuration and data, Composer 2, applicable license texts and existing M2T payloads. Preserve `/usr/local/bin/php` (the `m2t-php-process` interpreter), `/usr/local/bin/composer` (hashed by `cmd_batch.sh`), INI discovery, 4G limit, OPcache defaults/override and blacklist. Record exact resolved inputs and versions for review.
- Resolve shared library owners for PHP and every module against Bookworm. Install runtime packages with current applicable security fixes and no recommendations. Check dynamic features separately, including TLS/CA, GD, ICU, XML, ZIP and database support. Preserve shell utilities, process control, rsync, tar, MariaDB client and dump, Git, SSH, unzip, curl, tini, UID/GID, mount ownership, paths and environment. Keep dpkg metadata and copyright files. The stock runner must still support `tests/Dockerfile`.
- `tests/live/hooks.sh` currently compiles PCOV inside a derivative. Build it against matching PHP ABI in a separate stage, copy only the module/config into a derivative of the candidate, and exercise both the absent-driver rejection and enabled hook. Document this migration for custom images. Keep coverage off in stock. Maintain the narrow `.dockerignore` and existing `image.sh` source hash inputs.

### A — Bind the statements at the staged OCI boundary

`stage()` currently exports an unnamed OCI layout. BuildKit's image writer (`moby/buildkit` at `7cbc3e4490e7`, `exporter/containerimage/writer.go:341–355`) derives default subjects from image names. Supply the intended versioned image name for each **local** export, with no push or registry mutation. Confirm actual behavior with the selected Buildx/BuildKit versions. Preserve existing coordinates by digest on reuse.

In `local_image()` retain blob, platform, index annotation and predicate checks. Before consuming **each** SPDX or SLSA predicate require a nonempty list of named subjects whose SHA-256 values all equal the runtime descriptor digest. Fail on malformed or contradictory evidence, including a bad statement followed by a good one. Keep support for existing valid SLSA shapes. Apply the same check on recovery before the first publication write. Do not rewrite statements or substitute the index/config digest. Empty builder IDs limit attribution; document that explicitly. A new signing system or invented identity would not address the observed defect.

Keep `pair.json`, `review_id`, encrypted layouts/reports and the public v1 contract. The existing index digests already commit to the manifests and statements. Document how to follow these links from the sealed layouts; extracted predicate files alone lose the subject.

### S — Preserve Minimum by default

Keep `3.10.0-m2t.1` (tree `5aa1b038b5eb403ff19059e54eb0df58d6476eb7`) unless the coordinator supplies a verified Ubuntu 24.04 amd64 fix for affected packages and a usable reference. Verify package versions against vendor evidence. Only evaluate a base digest refresh or narrowly targeted OS update in the existing base step. Never substitute Guava (including an Android variant), modify jars, upstream archive/SHA-512, bundled JDK, plugins, `opensearch.yml`, JVM options, processor limits, cache or memory policy. Record unresolved findings for the operator.

Compare isolated reference and trial on the same host, daemon, two CPUs, equal default 128 MiB heap, JIT/G1, cache conditions and workload. Record image and package identities, size, repeated readiness times, peak and steady memory, indexing/search latency, result correctness, shutdown, OOMs and restarts. Check fresh/reused Magento integration and GraphQL search/reindex when changing the recipe. Compare like phases and observed variation; do not infer equivalence from a single healthy start. Stop and report harmful risk or uncertain results; keep the original recipe and hold qualification. No tuning to offset a regression.

Only retain a proved change under a fresh `recipe-version` and matching image version label (next unused `3.10.0-m2t.N`); align base pin/label and guide. `search_runtime.py` hashes exactly four recipe files. Preserve that inventory, the six-layer smoke and previous coordinates. Validate the new tree, runner pairing, package and both image digests afresh. Do not mutate existing sandboxes.

### E — Make the existing review actionable

Extend `docs/installation-global.md` with a worked **synthetic** review row and instructions for the authorized operator. Keep actual review records private per `SECURITY.md`. Use one attempt, artifact IDs/checksums, revision, original compressed package hash, both indices, amd64 manifests and scan config IDs. Reconcile package contents, all layers, SPDX, SLSA, scans and actual installed/copied components. Include:

- Binary/source package names and exact versions, upstream provenance and modifications. Check Debian/Ubuntu packages, PHP and extensions, Composer and bundled dependencies, OpenSearch libraries and the exact bundled JDK. Account for scanner blind spots and restricted/unknown licenses. Preserve actual notices for copied binaries, M2T `LICENSE`/`NOTICE`, OS copyrights, OpenSearch notices and `jdk/legal/`.
- Per finding or justified group: affected component, severity, vendor applicability, fixed version if available, remediation or residual risk, evidence and responsible reviewer. Distinguish headers from host kernel and scanner suggestions from compatible fixes. Compare inventories and findings using comparable scanner data; never infer safety from a successful scan.
- For applicable source obligations, identify exact matching source, patches, build material and checksums, delivery method, recipient instructions, tested retrieval, retention/offer terms, deadlines and owner. Verify the actual content from the recipient perspective. Use a written offer only where permitted and demonstrably fulfillable. Generic upstream links, private CI evidence or an unverified offer cannot establish delivery. Keep missing data explicitly pending; do not fabricate links or certify compliance.

Keep contribution rights, private data checks and unresolved findings in the existing manual decision. Withhold `M2T_COMPOSITION_REVIEW` until resolved by the authorized party. No additional public assets or CI gate. Changed bytes require new review; later publication, consumer proof, promotion, release and anonymous access remain separate.

## Risks / Trade-offs

- **Runtime drift:** Dynamic libraries and custom extension builds can fail despite a passing module list. Exercise the actual runtime and derivative before accepting the split.
- **Exporter variation:** A named export may still omit subjects. Stop candidate preparation and report the tool versions and evidence; never relax binding for old coordinates.
- **Unverified source or performance:** Local preparation can finish with a documented hold. It cannot substitute for exact candidate review or authorize distribution.

## Migration Plan

Validate locally with isolated resources. If a trial fails, retain the last verified inputs, record the blocker and discard only owned trial resources. Existing digests, installed versions and aliases stay intact. Any later release action requires separate authorization.

## Evidence matrix

| ID | Acceptance and boundary | Focused proof before broad checks | State |
| --- | --- | --- | --- |
| R | Runner layers, PHP tools, custom coverage | `tests/image-smoke.sh`, actual layer/package inspection, `tests/live/hooks.sh`, `tests/live/php-runtime.py` with candidate explicitly selected | Pending |
| A | Local export and recovered statement binding | Extend `tests/installer/image_publication_test.py` with valid and conflicting layouts for both images, no-write failures; verify a real local export and reused layout | Pending |
| S | Unchanged Minimum or measured OS-only fix | Compare tree with baseline; if changed, `tests/search-image-smoke.sh` and checksum rejection, comparative workload above, installer pairing tests | Pending |
| E | Notices, component decisions, source access, privacy | Inspect image and package notices, rehearse evidence mapping and unresolved case; `package_test.py` and encrypted/public handoff tests | Pending |
