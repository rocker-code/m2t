# Proposal

## Why

Issue #14: in Rancho milestone 31 two `m2t test` runs (one on a brand-new instance) stopped before PHPUnit with `Error when reading /var/lib/rabbitmq/.erlang.cookie: eacces`. The GraphQL path already prevents and recovers this failure, but the integration path has neither, and its failure output does not say whether readiness, m2t preparation or PHPUnit failed, nor why a service failed.

Root cause, established from the local `rabbitmq:3.13-alpine` image (3.13.7, `sha256:d7af1c87…`) metadata and history, not from a live reproduction:

- the image ships no cookie, sets `HOME=/var/lib/rabbitmq` for every process, declares `VOLUME /var/lib/rabbitmq` (mode 1777) and symlinks `/root/.erlang.cookie` to the data-dir cookie;
- `instance.yaml` runs the image's healthcheck `rabbitmq-diagnostics -q ping` as root every 3 s, including during the start period;
- if the healthcheck's Erlang CLI runs before the broker (dropped to uid 100 by the entrypoint) writes its cookie, Erlang creates `/var/lib/rabbitmq/.erlang.cookie` as `root:root 0400`, and the broker then fails with `eacces`. That is a timing race, so it also hits fresh instances on slow or busy hosts;
- a container restart reruns the entrypoint's ownership pass on the data directory, which is why the existing one-time GraphQL restart recovers, and why one restart is a sound bounded recovery.

`graphql.yaml` already avoids the race by creating the cookie with the right owner before the broker starts. `instance.yaml` does not.

## What Changes

- Integration AMQP (`compose/instance.yaml`) creates a private cookie owned by the rabbitmq uid before starting the broker, as `graphql.yaml` already does. It keeps the existing data volume: no new tmpfs, image or volume change.
- A shared readiness helper in `lib/instance.sh` replaces the cookie recovery currently inlined in `cmd_graphql.sh`, and both `m2t test` and `m2t graphql` use it. When AMQP is the only failed service and its log shows the cookie `eacces` signature, the helper restarts only this instance's AMQP once and proves readiness again. Any other failure, or a second failure, ends with exit 69.
- Readiness-failure diagnostics: each failed service with its state, health and last healthcheck output, a bounded log excerpt with credentials redacted, the recovery actions attempted and the time the readiness phase took. Docker becoming unreachable during readiness is reported as such and is never treated as an AMQP failure.
- `m2t test` names the failed phase: `services` (readiness), `snapshot`, `preparation` (runner steps before PHPUnit) or `phpunit`, using a phase marker the runner writes to its tmpfs. The exit status stays exactly as it is today.
- The GraphQL path keeps its HTTP stop/sync guards, lock order, phase reporting and existing final diagnostics, now passed through the same redaction.
- Docs (README, SKILL.md) describe the supported automatic recovery, what it never retries, and the manual steps (`reset`/`down`) to use only when recovery fails.

No exit code is added or changed (`m2t --help` table unchanged). No new CLI option.

## Capabilities

### New Capabilities
- `test-service-readiness`: service readiness, bounded known-failure recovery, phase-attributed failure reporting and redacted diagnostics for the disposable `m2t test` and `m2t graphql` instances.

### Modified Capabilities
<!-- None: GraphQL's existing phase/diagnostic requirements remain true; integration's base spec is still in the unarchived change integration-test-runner-per-worktree and is not edited. -->

## Impact

- Code: `skills/m2t-integration-tests/scripts/lib/instance.sh`, `lib/cmd_test.sh`, `lib/cmd_graphql.sh`, `scripts/compose/instance.yaml`, `runner/bin/m2t-run` (phase marker only).
- Tests: `tests/cli/instance.bats`, `tests/cli/graphql-command.bats`, `tests/cli/timings.bats` (plus a new `tests/cli/readiness.bats`), `tests/live/graphql-amqp.sh` extended to the integration compose file and to a second, concurrent instance.
- Runner image: changes because `m2t-run` changes. Clone mode rebuilds it automatically; the published image follows the normal publish flow. The vendor key follows the image id, so the vendor cache is rebuilt once.
- Existing integration instances: Compose recreates the `amqp` container once on the next run because its entrypoint changed. The data volume is kept.
- Siblings: #11 (live progress) touches the same `cmd_test.sh`/`cmd_graphql.sh` phase flow and likely `m2t-run`; #12 (run registry) can consume the phase name and recovery actions later but is not a dependency; #13 touches `m2t-sync`/vendor build only.
