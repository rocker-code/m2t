# Tasks

## 1. Select the application from the Git worktree (E1, E3)

- [x] 1.1 Reuse the safe v1 settings and explicit-root checks from `project.py` in the E2E input path. Extend `tests/cli/e2e.bats` with committed `src`, `.` and `shop/web` layouts based on `tests/live/project_initialization.py`. Verify absent and sparse settings, invocation from a module, ignored nested configuration and selection without suite files or `init`.
- [x] 1.2 Replace the fixed `src/composer.json` check for an absent ID in `e2e.py`. Verify `stopped` for valid layouts, `recovery_required` for absent seed/reset targets and no provisioning by observation. Test invalid settings, missing roots, traversal, links and crossed checkouts beside a valid decoy `src/`: `up` must return 78, English guidance and null URLs before provisioning.
- [x] 1.3 Separate the invalid settings fixture in `tests/cli/e2e.bats` from the existing adapter, drift and protected-file checks so each test exercises its intended failure. Document the top-level configuration, precedence and three layout examples in the English skill and Portuguese `docs/wiki/E2E.md`; check them in `tests/installer/agent_guidance_test.py`.

## 2. Prepare the selected installation (E2, E4)

- [x] 2.1 Make required files, exclusions and fingerprint inputs relative to the selected Magento root in `e2e_inputs.py`. Test all five required files and compare the staged file list with the authorized set. Include tracked and local protected entries, a nested checkout, a sibling Magento application, an ordinary module and an unselected adapter. Verify excluded contents are never opened and selected drift fails.
- [x] 2.2 Feed the sanitized application and original relative directory to both dependency operations. Verify the two calls agree, equal Composer files in different roots produce distinct revision identities and no unrelated application reaches the builder.
- [x] 2.3 Package the approved application under `/app/src` and keep adapter scripts and declared dump inputs separate. Test the committed fresh and dump layouts, including a selected template inside Magento, conflicting destinations and forbidden paths through other installations. Check the guide's path examples against the fixtures and preserve the independent E2E rendering tests in `tests/runner/e2e.bats`.

## 3. Protect reuse and authorized cleanup (E1, E3)

- [x] 3.1 Bind the private installation record to the normalized root while retaining worktree/ID ownership. Extend `tests/runner/e2e.bats` to verify compatible legacy `src` records and rejection of a different root with identical files by `up`, `status`, `seed` and `reset` before mutation. Assert `incompatible`, exit 78 and null URLs.
- [x] 3.2 Recheck selection during preparation and before mutation or publication. Simulate a changed root during copying and installation; verify no false readiness, no replacement of existing data, bounded JSON v1 errors and safe English guidance for unexpected failures.
- [x] 3.3 Keep the verified preview and confirmed removal independent of current application validity. Extend recovery and isolation checks for changed or invalid settings, missing consent, busy or uncertain ownership, repeated removal and unaffected neighbors. Retain the corrupt-baseline preview test.
- [x] 3.4 Update the skill and guide with fresh-ID and authorized retirement examples. Verify guidance and distribution tests cover withholding URLs, preview with an input error, preserving ambiguous targets and the distinction between reset and retirement.

## 4. Verify the complete agent workflow (E1–E4)

- [x] 4.1 Exercise `tests/live/e2e.sh` on authorized disposable Magento checkouts for unconfigured `src/`, configured `.` and `shop/web`, covering both adapter modes. Verify the host probe, seeded product and cart, compatible repeat with the same port, ready `status`, reset, preview and confirmed teardown. Compare checkout contents, permissions and ownership before and after.
- [x] 4.2 Exercise the root switch with a live ID and a neighboring sandbox using `tests/live/e2e-recovery.py` and `tests/live/e2e-isolation.sh`. Confirm the old port and data survive rejection, restoring the selection allows reuse, and authorized cleanup after another switch removes only the original target. Record reproducible commands and sanitized success and failure JSON v1 examples for #76, identifying any unavailable live evidence.

## Verification for #76

Run from the candidate repository on an isolated executor with Composer access, a matching `M2T_RUNNER_IMAGE` and a private `XDG_STATE_HOME`. The public demo uses `magento/magento2` at `184e8726ed1d9506c7d91dbf00fa107fe29b4498`. In a disposable Git checkout, commit that tree under both `src/` and `shop/web/` and copy `tests/fixtures/e2e/demo` to `.m2t/e2e/demo`. Leave `.m2t/config.json` absent. For the root layout, commit the same application at `.` with `{"version":1,"magento_root":"."}`. For nested installation, use an authorized disposable fixture with `{"version":1,"magento_root":"shop/web"}` and its own committed project-relative installation inputs.

```sh
set -eu
export PATH="$PWD/bin:$PATH"
tests/live/e2e.sh "$demo" demo "$demo_revision" check-src
tests/live/e2e.sh "$root" demo "$root_revision" check-root
tests/live/e2e.sh "$nested" "$adapter" "$nested_revision" check-nested
```

All three cycles passed the host probe, catalog and cart assertions, same-port reuse, ready status, reset, preview and repeat removal. The checks compared Git contents against the pinned commit and verified path modes, UIDs and GIDs before and after each cycle.

For the two-ID check, use the same disposable demo and two unused IDs:

```bash
set -euo pipefail
api() { m2t --worktree "$demo" e2e "$@" --sandbox-id neighbor --json; }
api status | jq -e '.state == "stopped"'
trap 'api down --yes' EXIT
api up --adapter demo
api seed --scenario catalog
tests/live/e2e-isolation.sh "$demo" --switch-root neighbor review --disposable
api down --dry-run | jq -e '.preview.database and .state == "ready"'
api down --yes | jq -e '.state == "stopped"'
trap - EXIT
```

The isolation driver ran `e2e-recovery.py --disposable --retire-after-switch` on the second ID. With `shop/web` selected, `up`, `status`, `seed` and `reset` rejected reuse. The original listener and file, cache, session and queue markers survived. Restoring `src` returned the same URL. After another switch, the failed preview retained the database and six container roles. Two confirmed removals returned `stopped`; the seeded neighbor still served its product at its original URL. Its separate teardown and the checkout integrity check passed.

Observed JSON v1 for the public demo, with the ID and port replaced:

```json
{"version":1,"action":"up","sandbox_id":"review","adapter":"demo","state":"failed","result":"error","exit_code":78,"base_url":null,"graphql_url":null,"error_code":"incompatible","guidance":"Use a fresh ID or authorize exact retirement before recreating."}
```

```json
{"version":1,"action":"up","sandbox_id":"review","adapter":"demo","state":"ready","result":"ok","exit_code":0,"base_url":"http://127.0.0.1:18080/","graphql_url":"http://127.0.0.1:18080/graphql","error_code":null,"guidance":null}
```
