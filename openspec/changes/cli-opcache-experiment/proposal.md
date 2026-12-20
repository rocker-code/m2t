## Why
Baseline run 40447989793 showed 29.912/31.728 seconds in bootstrap and OPcache installed but disabled for CLI. Evaluate OPcache alone before changing sandbox lifecycle or cleanup.

## What Changes
Expose an opt-in CLI OPcache mode, make it selectable in the manual benchmark and verify the measured process actually honors it. Retain default-off local behavior and current cleanup semantics.

## Capabilities
### New Capabilities
- `cli-opcache`: controlled CLI OPcache experiment and runtime verification.

## Impact
Runner PHP/image/Compose, benchmark workflow/report, CLI validation, documentation and tests. No consumer code/pipeline changes, sandbox reuse, JIT, full-suite benchmark or performance budget.
