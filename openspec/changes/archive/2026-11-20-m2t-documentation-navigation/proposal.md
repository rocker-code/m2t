# Proposal

## Why

Issue #32 asks for a short operational README and complete documentation in the GitHub Wiki. The current README mixes onboarding with long reference material.

## What Changes

- Prepare focused pt-BR Wiki pages, a section migration inventory and a concise README using the curl install/update contract from #31.
- Preserve executable specs, fixtures and essential offline agent instructions.
- Reconcile the existing remote Wiki (at `f3a2e27`, currently only a placeholder `Home.md`), publish and verify pages before removing their source sections. Read access is confirmed; write access remains unproved. If publication is unavailable, keep the existing README and the reviewable candidate without claiming migration succeeded.
- Reconcile skill references only with destinations actually available.
- For this issue's acceptance evidence, validate skill discovery in a fresh OpenCode
  session only, per the owner's [DECISION] on #32 (20/11/2026). Do not run or claim
  Codex discovery. The delivered #31 installer/updater and its existing support
  for other clients are unchanged.

## Capabilities

### New Capabilities
None. Documentation-only change, skip_specs enabled.

### Modified Capabilities
None.

## Impact

README, docs/wiki publication sources, section mapping and documentation links. No runtime changes. #31's scripts are merged in main and the image publication job passed; final onboarding still requires an authenticated installation/update smoke and live Wiki verification. Wiki publication requires separate authenticated write access, not inferred from a successful read.
