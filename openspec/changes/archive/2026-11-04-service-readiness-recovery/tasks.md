# Tasks

## 1. Prevent the integration AMQP cookie race

- [x] 1.1 In `skills/m2t-integration-tests/scripts/compose/instance.yaml`, give `amqp` the reviewed `graphql.yaml` entrypoint/command, which creates the cookie when missing, chowns it to rabbitmq and sets 0400 before `exec docker-entrypoint.sh rabbitmq-server`. Keep the data volume (design D1). Verify that the CI "Compose template renders without host ports" command still passes and that the rendered `amqp` has the entrypoint.
- [x] 1.2 Extend `tests/live/graphql-amqp.sh` to check both compose files: a fresh boot is healthy with cookie `100:101`; after an injected `chown root:root` of the cookie, `compose restart amqp` returns to healthy with `100:101`; a second concurrent smoke instance's amqp container keeps the same id and stays running. Verify by running `tests/live/graphql-amqp.sh m2t-runner:dev` (Docker, amqp only), and update the README live-test line.

## 2. Shared readiness, recovery and diagnostics helper

- [x] 2.1 In `lib/instance.sh`, extract `m2t_service_states` from `m2t_instance_up` without changing its exit contract, and add `m2t_redact`, `m2t_service_diagnostics` and `m2t_services_ready` as in design D2/D3. Verify that the existing `tests/cli/instance.bats` passes unchanged.
- [x] 2.2 Add `tests/cli/readiness.bats` for T1a, T2, T3, T3b, T4 (compose args carry `-p <instance>`, single `restart amqp`) and T7 (redaction, including the cookie signature surviving it). For T1a, assert that a recovered run prints no `error:` line. Verify with `tests/run.sh tests/cli/readiness.bats tests/cli/instance.bats`.

## 3. Use the helper in both commands

- [x] 3.1 In `lib/cmd_graphql.sh`, replace the inline cookie recovery with `m2t_services_ready` at the same point in the flow, and pipe the final diagnostics through `m2t_redact` (D5). Skip the final `logs --tail 80` dump when the failing phase is `services`. In `tests/cli/graphql-command.bats`, update only the stubs (`config --services` listing the readiness services incl. `amqp`, `ps -a --format` states, a successful `docker version`, `docker inspect`) in the tests that reach readiness, keeping every assertion, and add an assertion that an exited `http` does not block recovery. Verify with `tests/run.sh tests/cli/graphql-command.bats tests/cli/graphql-identity.bats`.
- [x] 3.2 In `lib/cmd_test.sh`, use `m2t_services_ready`, capture the `m2t-sync` status, record the `services`/`snapshot` timing rows on failure, clear the marker before `m2t-run`, read the runner phase marker and print the phase failure line, returning the original status (D4). On a services or snapshot failure, skip the runner-side exports and `m2t_record_last_run`. In `runner/bin/m2t-run`, write `/m2t/out/phase` (`preparation` as the first statement after sourcing the lib, `phpunit` before PHPUnit). Extend `tests/cli/timings.bats`/`readiness.bats` for T6 and add the T8 runner check. Verify with `tests/run.sh tests/cli/timings.bats tests/cli/readiness.bats tests/runner`.
- [x] 3.3 Update `README.md` (exit-69 row and troubleshooting, the GraphQL AMQP paragraph now shared by integration, supported recovery scenarios and the manual `reset`/`down` steps used only when recovery fails) and the 69 row of `skills/m2t-integration-tests/SKILL.md` (m2t already performs the single AMQP recovery, so agents must not blindly retry). Verify that the documented commands and messages match the implemented output.

## 4. Final verification

- [x] 4.1 Run the CI-equivalent gates on the final candidate: ShellCheck (the CI command from `.github/workflows/runner-image.yml`), `python3 -m unittest discover -s tests/benchmark -p "*_test.py"`, `tests/run.sh` (full), `tests/image-smoke.sh m2t-runner:dev`, the compose render check, and `tests/live/graphql-amqp.sh m2t-runner:dev`. Record results in the PR, and also record a real `m2t test` on a Magento worktree if one is available (optional evidence).
- [x] 4.2 Run `openspec validate service-readiness-recovery --strict` and confirm that every spec scenario maps to a passing test in the design matrix.

## Workflow follow-up

- Archive the change on the feature branch after the gates pass, and inspect the synced `openspec/specs/test-service-readiness/spec.md`.
- Coordinate the rebase with #11/#12 using the design's touched-functions table.
