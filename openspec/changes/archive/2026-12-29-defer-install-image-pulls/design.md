# Design

## Context

At `a93a8877a4836c12c6eec674c86f24d058dbd92f`, `scripts/distribution.py` verifies the archive before executing its installer. `scripts/install.py` still requires Docker and verifies two live images before switching links. `scripts/smoke-public.py` assumes both are now local. See #138 and #139 effective contracts and #140 I1–I5.

## Goals / Non-Goals

Keep one installation usable across projects with verifiable per-command resources. Preserve the transitional installed 2.4.9 GraphQL proof on php84 and Minimum. Leave init selection, service provisioning, sandbox lifecycle and project configuration to their owning issues. No new flags, assets, network services or publication changes.

## Decisions

1. **Trust the verified release.** Keep tag, schema 1 approval, archive size/checksum, strict inventory, duplicate-key rejection, recipe inputs and schema 2 checks before activation. In `verified_catalog`, checking the union of IDs alone misses swapped runner assignments or duplicate profile names. Compare the complete typed matrix to trusted revision 1 policy (including versions, roles and mappings for m247/m248/m249) using a bootstrap-owned expectation checked against `compatibility.json`. Keep nine exact IDs, pinned upstream manifests, distinct official runner indexes, linux/amd64 and approved php84/Minimum equality. Never import downloaded code to decide archive trust. Regenerate both shell entry points with `scripts/render-bootstrap.py`.
2. **Keep activation independent.** Drop Docker prerequisites and image calls from the new packaged installer. Preserve `check_previous`, the installation lock, private staging, help check, full reuse validation, link rollback and atomic switch. Retain the directory suffix for compatibility; a matching runner alone cannot authorize reuse. Reject conflicting contents at an occupied coordinate. Only exact `PREVIOUS_RELEASES` identities use the historical inventory and original verified installer. Missing catalog data never selects that path.
3. **Installed handoff for #141.** Resolve `${XDG_DATA_HOME:-$HOME/.local/share}/m2t/active` once per invocation to `versions/<revision>-<php84 digest hex>`. Provide a shared installed reader under `skills/m2t-integration-tests/scripts/lib/` that takes the resolved package and requested image ID and returns its verified `{ref, platform}` or a bounded configuration failure. Bind sibling `image-catalog.json` and `compatibility.json` to the manifest inventory, package identity, `manifest.sha256`, `runner-image`, `search-image` and recipe. Reject missing, linked, inconsistent or tampered managed inputs before Docker; retain source checkout and explicit override semantics. No persisted project selection. A new command reads the new package; running commands retain their resolved resources.
4. **Move live checks to use.** In `image.sh` and `search_runtime.py`, inspect only required managed digests, pull on absence and inspect again. Before use require expected repository digest, valid image ID, platform, source, kind and current installer label checks (runner version/revision and search binding; Minimum recipe tree/version and upstream checksum, permitting a reused revision). Fail closed on mismatch; suppress raw registry errors. Standalone `exec` uses php84, never search. Keep read-only paths free of downloads. Avoid prefetching all variants or refreshing a warm match.
5. **Preserve independent proof.** Separate explicit anonymous pair acquisition in public smoke from setup confirmation. Keep `scripts/release-images.py` full anonymous readback and `scripts/verify-consumer-search.py` live identity/attempt checks. The installed consumer must work from a cold store without relying on installer pulls. Preserve historical CI evidence for the pinned example.

## Risks / Trade-offs

- First use can fail offline → document Docker/Compose and registry access at runtime, concise retry guidance and warm reuse.
- New revision normally changes the approved runner → compare required digests across releases. Test an unchanged warm selection with an unrelated variant change in isolated fixtures; separately prove a genuine changed runner is fetched without pulling unrelated IDs or pruning.
- Validation drift across generated and installed readers → exercise common corrupt fixtures, generated parity and the actual installed CLI.

## Migration Plan

Document both bootstrap readers as prerequisites for future catalog distribution. Example: update a valid supported single-runner layout with `update.sh` and check fresh completion, active version, help and both skills. On verification failure retain the previous command and retry after correcting the release. For deliberate rollback use the checked update script with `--version 0.3.0-rc.4` where supported; expect the original Docker checks and eager downloads. Never edit manifests or repoint links to bypass validation. No release or deployment here.

## Test preflight and evidence

Policy at the base above: `AGENTS.md`, `.github/workflows/runner-image.yml`, installed develop `references/TEST_STRATEGY.md` and `WORKTREES.md`. Recheck at Apply. Run focused samples before broad checks. Use temporary HOME/XDG, synthetic projects, fake endpoints, Docker call logs and test-owned cleanup. Confirm discovery, fixture paths, actual checkout, tools and isolated Docker resources before expensive runs. No host Magento vendor installation required for stub tests.

| Acceptance | Consumer and risk | Proving check | Evidence |
|---|---|---|---|
| I1 | Generated entry points and `install.py` currently demand Docker | Extend `tests/installer/distribution_test.py` both shells, reinstall, update, no Docker and failing spy; `bootstrap_test.py` parity | Pending |
| I2 | `check_previous` and version reuse risk local state loss | Extend legacy upgrade, exact pin, concurrency and two-worktree fixtures with project, sandbox, cache and PATH sentinels | Pending |
| I3 | `distribution.py` and switch may accept incomplete releases | `package_test.py` invalid catalog/profile preserving ID union; distribution corruption, interrupted switch, prior CLI help and links | Pending |
| I4 | Installed `cmd_exec.sh`, `image.sh`, search and diagnostics lose eager verification | Installed help/version/doctor and standalone tool cold/warm spy; reject wrong local and pulled identities, missing metadata, secret-bearing errors | Pending |
| I5 | Installed commands and public smoke assume eager pair | Two-release installed project smoke with changed unrelated variant and warm required refs, changed/missing required ref, exact call log; simulated anonymous smoke and `image_publication_test.py` consumer regressions | Pending |

Retain installer discovery, site, CLI, shell and repository-required local and hosted checks. Simulations cannot establish public availability or protected release proof.
