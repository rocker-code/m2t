# Using M2T with agents

## Configure a project

With [M2T 0.4.4 or later](https://github.com/rocker-code/m2t/wiki/Installation), open your Magento project in a fresh agent session and paste:

```text
Use the m2t-setup skill to configure m2t for this project.
```

The [setup skill](https://github.com/rocker-code/m2t/blob/main/skills/m2t-setup/SKILL.md) checks the managed CLI, version and worktree. It asks for unresolved application and PHPUnit choices and permission for missing files and image preparation. Expect a concise report of the root, version/profile when known, created and preserved files, suite gaps, diagnostics and next action. A single command request stays within that scope. Installation requires permission; updates require an explicit request. For older releases or manual setup, follow [Configuration](https://github.com/rocker-code/m2t/wiki/Configuration). For missing skills or failed checks see [Troubleshooting](https://github.com/rocker-code/m2t/wiki/Troubleshooting).

## Run tests and tools

Follow the [distributed skill](https://github.com/rocker-code/m2t/blob/main/skills/m2t-integration-tests/SKILL.md). Confirm the global CLI, target worktree and selected test files. Start with `m2t exec -- php -v`. Prefer a focused unit test for isolated logic, integration for Magento services, GraphQL for real functional HTTP and E2E for an external client. Respect project suite requirements. Obtain permission before creating configuration, writing source or Git metadata, committing, pushing or discarding state. Never search other checkouts for credentials. Use public `m2t doctor` and `m2t status`; leave Docker investigation to a human operator.

For [Functional](Daily-use.md#check-a-storefront-in-a-browser), confirm Linux
amd64 Docker, initialization, locked development tools and tracked store inputs.
Run `m2t functional M2tStorefrontProductTest` or select one reviewed guest XML
with `amOnPage`, `click` and scoped `see`. Require an executed case and
positive assertions. Keep logs private. On failure, read the reported ID with
`m2t logs <execution-id> --tail 30` and verify job ownership before recovery.

For [SOAP](Daily-use.md#run-a-native-soap-test), verify the tracked SOAP XML,
bootstrap, locked tools, PHP SOAP and clean synthetic tenant. Grant one required
leaf at most. Check actual assertions and disposal; use `m2t logs <id> --tail 30`
privately to distinguish WSDL, transport and assertion failures.

```sh
m2t soap dev/tests/api-functional/testsuite/Magento/Customer/Api/GroupRepositoryTest.php --filter testCreateGroupSoap --resource Magento_Customer::group
```

For [REST](Daily-use.md#run-a-native-rest-test), verify initialization, the native
REST XML and bootstrap, synthetic functional inputs and permission before running:

```sh
m2t rest dev/tests/api-functional/testsuite/Magento/Customer/Api/GroupRepositoryTest.php --filter testCreateGroupDuplicateGroupRest --resource Magento_Customer::group
```

Default to no grant. Require verified assertions and cleanup; use the private
execution ID for diagnosis. Preserve native errors and never broaden access on retry.

## Private logs: summaries first

**Never start `-f` or `--follow` unless the user explicitly asks you to follow
the execution.** Permission to run tests or implement this feature does not
authorize follow. Never fill a wait with `tail -f`, repeated reads, polling
loops or streaming subprocesses. Wait for completion. Do not routinely open
complete successful logs.

- **Agent after failure:** `m2t logs <id> --tail 30` with the reported ID.
  Inspect only the relevant excerpt. Expand it only for a concrete diagnostic
  need. Protect unredacted output; it may contain secrets or control bytes.
- **Operator in another terminal:** `m2t logs -f`. Only this separate reader
  supports streaming. Ctrl+C stops the reader alone (exit 130).

`m2t logs` reads the last 100 lines locally by default. Without an ID it
selects the latest start in the current or selected worktree across `test`,
`graphql`, `unit`, `static`, `rest`, `soap` and `exec`. Unassociated history requires an ID. Keep the
producer's exit status: reading a partial log cannot prove a test outcome.

## Wait for a known execution

- Keep the execution ID and next expected event in the current task context.
  While that execution is known to be active, wait for the executor's native
  completion notification or do independent work. On automatic reactivation,
  resume the same wait for the same ID. Silence alone is not a sign of a stall.
  Do not repeat investigation, poll run/status, processes or systemd, send
  count-only updates, or launch the tests again.
- If the executor cannot notify you, use one supported bounded wait (for
  example, a foreground wait with an executor timeout). If it cannot wait,
  report the limitation and leave the result unresolved. Do not substitute
  sleep loops or model turns just to check progress.
- Use a point-in-time check for the same ID when the user asks for status,
  a reactivation has an unknown result, the execution fails, or there is a
  concrete sign of a stall. If it is still active, return to waiting.
- On completion, confirm the terminal result and original exit code for the
  same ID, and check applicable evidence integrity before reporting success.
  Active, incomplete, failed or unverified results do not establish success.

Use the evidence for the announced execution:

- **Standalone integration or GraphQL (`run-*`):** use
  `m2t runs show <id> --json` for a point-in-time check or to confirm the final
  state and original exit code. Use `m2t runs verify <id>` for terminal integrity.
- **Integration batch (`batch-*`, `m2t test --manifest`):** use
  `m2t batches show <id> --json` for a point-in-time check or terminal
  verification. `show` checks the batch record's integrity before returning
  JSON. Confirm the matching `batch_id`, `terminal: true`, `state: "passed"`
  and `exit_code: 0` before reporting success. The `show` process exit code
  describes the lookup, not the batch result. If the lookup fails, the result
  remains unverified. A verified child run does not establish the batch outcome.
- **Unit/static/exec:** use bounded executor results and
  private execution receipts, not `m2t.run` records.

## Asynchronous delivery cleanup

Collect the original project root and `exec-…` IDs from bounded summaries of
disposable project helpers (`--write`, `--git` or interactive). Only on explicit
request to release search memory, include the latest successful standalone
integration `run-…` ID from its summary. Skip persistent executions, project-free
preflight, batches, GraphQL and E2E. Dispatch a closeout subagent **only after
confirmed delivery** and only for a nonempty, fixed list of IDs and actions.
Let the main queue continue without waiting for the worker.

From anywhere, preview with the original root. Omit unrequested actions. Repeat
selectors only for distinct IDs. Confirm only authorized eligible actions from
the preview; if none qualify, stop there.

```sh
m2t --worktree "$project" gc selected --remove-exec "$exec_id" --stop-search "$run_id" --dry-run --json
m2t --worktree "$project" gc selected --remove-exec "$exec_id" --stop-search "$run_id" --yes --json
```

Record the worker exit and each `id`, `action`, `status`, `reason` in closeout,
including preview refusals. `would_remove` and `would_stop` are predictions;
`removed`, `stopped`, `absent` and `already_stopped` resolve targets. A missing
callback or output, `preserved` or `failed` stays unresolved. Exit 73 means
busy only; 78 takes precedence for unsafe evidence or failure. Keep test and
delivery outcomes separate. Diagnose and retry the same selection; never
substitute a newer ID, infer targets from logs or containers, escalate to
general GC, teardown, pruning or manual Docker changes, or delete a checkout.
Another admission revokes the earlier search request. The next compatible
`m2t test` resumes stopped integration search with its original backing.

Use [Engineering Principles](https://github.com/rocker-code/m2t/wiki/Engineering-Principles) to review verdicts, output size and permissions. Record any evidence you could not verify.
