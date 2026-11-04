# Design

## Context

See proposal.md (Why) for the incident and the root-cause evidence. Current code at `eb40523`:

- `lib/instance.sh` `m2t_instance_up` runs `compose up -d --wait`. On failure it reads `compose ps` states, prints `up.log` and **exits** 69 naming the failed and still-starting services. `m2t test` calls it directly (an exit, with no `services` timing row and no recovery). `m2t graphql` calls it in a subshell and inlines the cookie-signature check plus a single `compose restart amqp`.
- `compose/graphql.yaml` already pre-creates the AMQP cookie, on a tmpfs data directory. `compose/instance.yaml` uses the image's defaults: an anonymous `/var/lib/rabbitmq` volume and a root healthcheck.
- `cmd_test.sh` runs `m2t-sync` and then `m2t-run` under errexit. `m2t-run` does the platform check, DB provisioning and install config, then runs PHPUnit. The host cannot tell which of those steps produced a nonzero status: runner scripts use 64/65/69/76, PHPUnit uses 1/2/255, and an unexpected `set -e` failure inside a runner script exits 1.
- CLI behavior is proven by bats with stubbed `docker`/`m2t_compose` (`tests/run.sh`), and the fresh-boot AMQP state by `tests/live/graphql-amqp.sh`.

## Goals / Non-Goals

**Goals:** one shared, bounded readiness+recovery path for both commands; prevention of the race in the integration instance; phase-attributed integration failures; redacted, bounded diagnostics.

**Non-Goals:**
- General retry of services, Magento or PHPUnit.
- New exit codes or CLI flags.
- New `--timings` phase rows.
- Changing images, the vendor volume, or the instance volumes other than the AMQP entrypoint.
- Moving integration AMQP to tmpfs.
- Live phase-progress announcements (#11).
- Persisting run records (#12).
- Snapshot exclusions (#13).
- Splitting Magento's own sandbox install, which runs inside PHPUnit's bootstrap, into a separate phase: it stays reported as `phpunit`.

## Decisions

### D1. Prevent the race in `instance.yaml` with the reviewed GraphQL entrypoint, keeping the volume
Add the same `entrypoint: [/bin/sh, -ec]` + `command`, which creates the cookie if it is missing or empty, `chown rabbitmq:rabbitmq` and `chmod 0400`, then `exec docker-entrypoint.sh rabbitmq-server`. Keep the image's data volume.
- *Why not also tmpfs (full parity)?* Moving an existing instance's anonymous image volume to a tmpfs at the same path on Compose recreate is an unverified migration risk, and the volume is not part of the race. Pre-creation alone removes the race.
- *Why not only recovery?* Recovery costs a failed boot plus a restart on every affected first boot. Prevention is a one-line, already-reviewed pattern.
- Existing instances: the changed entrypoint makes Compose recreate `amqp` once. Compose carries the anonymous volume over, and the `chown` also repairs an already root-owned cookie (spec scenario "Existing instance with an unreadable cookie").

### D2. Shared helper `m2t_services_ready` in `lib/instance.sh` (returns, never exits)
```
m2t_services_ready:
  t0 = now; actions = none; cause = unknown
  (m2t_instance_up 2>first.err) -> status   # unchanged function; first-attempt stderr captured
  if status == 69:
     docker daemon unreachable?  -> error "Docker daemon became unreachable during readiness"; return 69
     states = m2t_service_states          # compose ps -a: service, state, health
     failed = services not running or unhealthy
     if failed == {amqp} and `compose logs --tail 100 amqp` has the eacces signature:
        cause = "AMQP Erlang cookie unreadable (eacces)"
        warn "services: $cause; restarting only AMQP of instance $M2T_INSTANCE (1/1)"; actions = "amqp restart x1"
        compose restart amqp && (m2t_instance_up) -> status
  if status != 0:
     print first.err (| m2t_redact) as context     # only on final failure
     m2t_service_diagnostics <failed + still starting>    # state/health, last health output, tail 40 | m2t_redact
     error "services phase failed after Ns; cause: <cause>; recovery attempted: <actions>"
  else if actions != none: log "services ready after recovery in Ns" (first-attempt error text is NOT printed as an error)
  return status
```
- Pass a subshell result, not an exit, so callers can record `services` timing and phase before returning. `m2t_instance_up` keeps its exit contract: `instance.bats` and other callers are unaffected.
- `m2t_service_states` is extracted from `m2t_instance_up`, which reuses it so there is a single `ps` format. It keeps only the services in the readiness set, `m2t_compose config --services` without `--profile`. The GraphQL `http` service (profile `http`, stopped on purpose before readiness) is therefore never counted as failed and never blocks or triggers recovery. The implementer verifies, with a bats stub listing an exited `http`, that this filter holds whether or not Compose's `ps -a` reports inactive-profile containers. Eligibility requires `failed == {amqp}` exactly. Still-starting services do not block eligibility, because the second readiness proof covers them. That proves T3: a DB or search failure never triggers an AMQP restart.
- Bounded by construction: one `restart` call, with no loop.
- Isolation: `m2t_compose` always passes `-p $M2T_INSTANCE -f <scope compose file>`, and the helper runs only after `m2t_lock_instance`. No `docker` call outside the instance's project/labels can mutate anything; `docker inspect` is read-only.
- Last health output comes from `docker inspect --format '{{range .State.Health.Log}}{{.Output}}{{end}}'` on `m2t_compose ps -q <service>`, truncated to its last lines. Containers without a healthcheck print "no healthcheck".
- Docker-lost check: `docker version --format '{{.Server.Version}}'`, the same probe `m2t_require_docker` uses. Startup unavailability keeps its existing 78 path.

### D3. Redaction `m2t_redact` (stdin filter in `lib/instance.sh`)
`sed -E`, case-insensitive. Keys must start at a word boundary that is not preceded by `.` or `/`, so the path `/var/lib/rabbitmq/.erlang.cookie: eacces` (the failure cause) survives unredacted. It masks values after `password|passwd|pwd|secret|token|cookie|authorization|api[_-]?key` with `:`/`=` separators (optionally quoted), and URL userinfo `scheme://user:pass@` → `scheme://[REDACTED]@`. It is applied to the new per-service excerpts to the first-attempt `up.log`/stderr context, and to the existing GraphQL final `logs --tail 80` and Magento log tail. In GraphQL, the final `logs --tail 80` dump is skipped when the failing phase is `services`, because the helper already printed per-service diagnostics. Credentials in these instances are test-only, but logs can echo arbitrary config, so the filter fails safe. No code path reads the cookie file.

### D4. Integration phase attribution
- `/m2t/out` is a tmpfs that lives as long as the runner container, so artifacts from earlier runs persist. The host therefore runs `exec -T runner rm -f /m2t/out/phase` before invoking `m2t-run`, and `m2t-run` writes `preparation` to `/m2t/out/phase` as its first statement after sourcing the lib, before the setsid re-exec. It writes `phpunit` immediately before invoking PHPUnit. A stale marker can never be attributed to the current run.
- `cmd_test.sh` wraps its phases. `services` uses `m2t_services_ready` and records `m2t_timing_record services "$status"`. `snapshot` comes from the `m2t-sync` status, which is now captured instead of relying on errexit, and records its timing row. The runner phase is read from `exec -T runner cat /m2t/out/phase`, best effort; if it is missing, the phase is `runner`. On nonzero status it prints `m2t: error: <phase> phase failed (status N)` and returns the original status.
- Behavior on `services` or `snapshot` failure: it writes the host timing rows, if `--timings` was given, up to and including the failed phase, and prints the phase line. It does **not** run the runner-side JUnit/timings export, so stale artifacts are never copied and there is no misleading "no JUnit" warning. It does **not** call `m2t_record_last_run`, matching today's die-before-record behavior. The existing export and `m2t_record_last_run` run only once the runner phase has started (`m2t-run` was invoked).
- *Why a marker rather than the exit code?* Exit codes overlap, for example `set -e` exits 1 inside runner scripts. *Why not parse output?* It is fragile and `--timings` is optional. The marker costs a runner image change, which clone mode rebuilds automatically.

### D5. GraphQL keeps its flow and calls the helper
Replace the inline block (`(m2t_instance_up)` + cookie grep + `restart amqp`) with `m2t_services_ready || status=$?`, at the same point: after HTTP stop and the HTTP-not-running guard, before the post-readiness HTTP guard and `m2t-stop`/`m2t-sync`. Keep `m2t_timing_record services "$status"`, all later guards, and the final diagnostics, now piped through `m2t_redact`. Keep the `GraphQL phase failed (status N)` warning.

### Expected touched files/functions (for serialization with #11/#12/#13)
| File | Functions/blocks | Sibling overlap |
|---|---|---|
| `skills/m2t-integration-tests/scripts/lib/instance.sh` | `m2t_instance_up` (extract states), new `m2t_service_states`, `m2t_services_ready`, `m2t_service_diagnostics`, `m2t_redact` | #12 may read states later; #11 none expected |
| `skills/m2t-integration-tests/scripts/lib/cmd_test.sh` | `m2t_cmd_test` from `m2t_instance_up` call through the end (services/snapshot/runner status, phase line) | **#11 high** (phase announcements), #12 medium |
| `skills/m2t-integration-tests/scripts/lib/cmd_graphql.sh` | readiness block (former lines 91-108) and final diagnostics block | **#11 high**, #12 medium |
| `skills/m2t-integration-tests/scripts/compose/instance.yaml` | `amqp` service only | none |
| `runner/bin/m2t-run` | two marker writes | **#11 medium** (PHPUnit progress flags) |
| `tests/cli/readiness.bats` (new), `tests/cli/graphql-command.bats` (AMQP tests and any test reaching readiness get stubs for `config --services` listing the readiness services incl. `amqp`, `ps -a --format`, successful `docker version`, and `docker inspect`), `tests/cli/timings.bats`, `tests/cli/instance.bats` | | #11/#12 may add cases in the same files |
| `tests/live/graphql-amqp.sh` | both compose files, injected bad cookie, second instance | none |
| `README.md` (exit 69 row, troubleshooting, GraphQL AMQP paragraph), `skills/m2t-integration-tests/SKILL.md` (69 row) | | #11 README likely |

Recommended order: whichever of #11/#14 merges second rebases. Shared helpers are named distinctly from any `m2t_phase_*` announcement helper so that the rebase stays mechanical.

### Test matrix (TEST_STRATEGY)
| ID | Scenario | AC / risk | Layer | Test |
|---|---|---|---|---|
| T1a | `m2t test`: only AMQP failed + signature → one restart, second readiness ok, run continues to sync/run; stderr has no `error:` line from the first attempt | AC1 | CLI (bats) | new `readiness.bats` |
| T1b | fresh integration AMQP boots healthy with cookie 100:101 0400; injected root-owned cookie + `compose restart amqp` → healthy again | AC1 real readiness, D1 | Live (Docker, amqp only) | extended `tests/live/graphql-amqp.sh` |
| T2 | signature persists after restart → exit 69, diagnostics state cause "AMQP Erlang cookie unreadable (eacces)" and "amqp restart x1", exactly one restart | AC2 | CLI | new `readiness.bats` |
| T3 | DB unhealthy (with or without AMQP signature) / search exited → no restart, 69, service named with health output and log excerpt | AC3 | CLI | new `readiness.bats` |
| T3b | Docker lost during readiness → 69 "daemon became unreachable", no restart; Docker absent at start → 78 | AC3 | CLI | new + existing prerequisite checks |
| T4 | recovery command scoped `-p <instance>`; second live instance's amqp container id/state unchanged after the first restarts | AC4 | CLI + Live | `readiness.bats` assertion on logged compose args; live script |
| T5 | GraphQL: one scoped restart, unrelated failure no restart, lock-before-HTTP-stop-before-sync order preserved | AC5 | CLI | existing `graphql-command.bats` (updated stubs, same assertions) |
| T6 | phase line: phpunit status 1 / preparation 69 marker / snapshot failure / missing marker → `runner`; status unchanged; timings rows incl. `services` on failure; services/snapshot failure performs no runner JUnit/timings export and no last-run record; host clears the marker before `m2t-run` | Expected behavior "distinguish phases", AC4 return policy, stale-artifact risk | CLI | `timings.bats` extended + `readiness.bats` |
| T7 | redaction masks `password=...`, `"token": "..."`, `amqp://u:p@`; keeps `Error when reading /var/lib/rabbitmq/.erlang.cookie: eacces` intact | sensitive data, cause visibility | CLI | `readiness.bats` (pure filter) |
| T8 | runner writes marker before prep and before PHPUnit | D4 | Runner bats or image smoke | `tests/runner/*.bats` if the harness can drive `m2t-run`; otherwise grep-level check in image smoke. The implementer picks the smallest option and records it |

No Magento end-to-end run is required: the boundary changed is service boot and CLI control flow. A real `m2t test` on a Magento worktree is recommended evidence when one is available, but it is not a gate.

## Risks / Trade-offs

- [The signature changes in a future RabbitMQ image] → Recovery would not trigger and the run fails with 69 and full diagnostics. Prevention (D1) still applies, and the image is pinned to 3.13.
- [Redaction misses a format] → Excerpts are bounded (40 lines per failed service) and the services carry only test credentials. The patterns are covered by tests.
- [AMQP is recreated once on existing instances] → One extra AMQP start on the first run after upgrading, with the volume kept.
- [Runner image change rebuilds the vendor cache once] → Expected for any runner change, as documented in the README.
- [Merge conflicts with #11/#12] → Touched-functions table above. The second to merge rebases.
- [Root cause inferred, not reproduced live] → The live test injects a root-owned cookie and proves the repair path against the real image. The race itself depends on timing and is not forced.

## Migration Plan

No data migration. Rollback is reverting the commit. Old instances keep working, and the AMQP container is recreated again with the old entrypoint. Hosts using an older published runner image get the `runner` phase fallback.
