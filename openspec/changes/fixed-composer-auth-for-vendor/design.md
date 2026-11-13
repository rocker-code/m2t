# Design

## Context

See `proposal.md`. `vendor.sh` currently obtains auth only inside `m2t_vendor_build`, after image/cache work; `cmd_exec.sh` independently reads legacy overrides after its source copy and only on a build miss. `test`, `unit`, `graphql` and grouped test mode prepare state before the current credential check. `container-php-execution` and `test-run-registry` still describe the old sources. #31's distribution PR #33 is merged; issue #31's administrative closure/onboarding does not gate this CLI change. #38 owns the `php -v` independent fast path, not this change.

## Goals / Non-Goals

**Goals:** One credential validator and builder-only reader; fail before image/cache/service preparation for vendor-dependent commands, including cache hits; keep existing security/exclusion guarantees and use no host PHP/Composer.

**Non-Goals:** Manage credentials, authorize arbitrary `exec` tools without vendor, install #38's fast path, or modify the #31 installer/consumer worktrees.

## Decisions

1. **Fixed host input and validation.** Resolve the path as `${HOME}/.composer/auth.json` from the executing process, never Composer or XDG environment variables. Reject unset/empty HOME, missing/non-regular/unreadable input and malformed JSON with distinct generic diagnostics; avoid printing filesystem error output or credential values. Use the existing host Python 3 prerequisite (documented for global installation) for JSON parsing via stdin/file descriptor, without putting contents in argv, logs or temporary files. Require a JSON object, as Composer's auth.json format expects; do not test credential validity against Adobe online in preflight. If Python 3 availability is not guaranteed for checkout usage, the Apply worker must verify the runtime prerequisite against actual packaging and choose a no-host-install alternative already available; do not silently add PHP/Composer to the host. A readability check must cover actual open/read, not merely `-r` (root can bypass permissions). Alternative: `jq`, not currently a declared prerequisite; container parsing would require starting Docker/image before the early-fail boundary.
2. **Preflight before environment preparation, but preserve registry contract.** Validate after argument/worktree/manifest selection and before runner-image resolution, cache lock, service startup and disposable source copy in each entry path. In `test`/`graphql`, the existing run-registry spec requires a record before preparation, so keep `m2t_run_begin` ahead of preflight and record the failure faithfully, without creating vendor/cache/service resources. In grouped mode validate before `m2t_batch_identity`/state creation, including resume; child tests repeat validation. In `unit`, check after selection; in `exec`, require auth only when a lock selects vendor preparation, checking before the first Docker/image/copy effect. Do not add a check to help/status/doctor or lockless exec. Alternative: check only inside `m2t_ensure_vendor`, which is too late for cold/warm early failure.
3. **Share builder-only read.** Reuse one validation/read helper for Magento vendor and generic `exec` builders; read in the builder branch after a successful preflight. Remove overrides as sources even if set, not as a silent fallback; preflight never reads them. Export `COMPOSER_AUTH` by variable name solely for the single ephemeral builder, never as a Docker argv value or persistent shell export; avoid diagnostics showing path components other than the documented fixed path. In generic exec, do not inherit an ambient `COMPOSER_AUTH` into the final tool process; the existing tool container already supplies an explicit env list. Alternative: bind-mount auth.json into builds; violates no host secret mounts and risks persistence.
4. **No cache-key or secret-snapshot migration.** Keep vendor cache identities, exclusions, locks and run-registry schema unchanged. The authorization prerequisite is independent of whether the cache was produced before the upgrade. Refresh docs in README, Wiki, quickstart and skill; remove instructions to export overrides. Existing public consumers must intentionally migrate to fixed HOME file; do not silently support both behaviors.

## Risks / Trade-offs

- [Global credential file is valid JSON but lacks required repository keys] → Composer owns repository authentication diagnostics; preflight checks format, not external account validity.
- [HOME points at the wrong user or file changes between check and builder read] → Reopen from the fixed path and validate again at build; failure remains safe, no fallback. Do not claim atomicity with external filesystem modification.
- [An early test-run failure might conflict with durable run history] → Retain the required pre-preparation run ID and finalize it as failed, but no cache, service or source preparation follows.
- [Secret in Docker inspect while builder is alive] → Ephemeral builder already uses environment injection; verify no enduring container/image/cache secret and no values in arguments/logs. Do not claim an active privileged Docker operator cannot inspect a running builder.
- [Host integration tests and CI use old overrides] → Move synthetic test fixtures to isolated HOME and preserve original worktree and user HOME. Avoid credentials in Docker stubs' logs.

## Migration Plan

Users place their own valid Composer auth JSON at `$HOME/.composer/auth.json` with appropriate permissions before vendor-dependent commands. Existing `COMPOSER_AUTH`/`M2T_COMPOSER_AUTH_FILE` exports no longer affect M2T. No cache migration, secret copy or installer change. Revert the CLI/doc update together if rollback is needed; old releases may still accept legacy overrides.
