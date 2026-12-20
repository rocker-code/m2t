## Why
M2T already uses tmpfs and a shared vendor cache, but does not expose reproducible phase timings. We need a fixed baseline before evaluating OPcache or sandbox reuse.

## What Changes
Add optional CLI phase reports and a manual M2T benchmark workflow. Execute a fixed read-only two-test Magento scenario twice on one instance. Record host preparation, PHPUnit wall time, benchmark-only bootstrap time, JUnit case times and environment metadata in GitHub summaries and artifacts.

## Capabilities
### New Capabilities
- `execution-measurements`: phase reports and a repeatable pipeline baseline.

## Impact
M2T scripts, runner, tests, documentation and its own workflows only. The application is checked out as a test specimen; no changes to its repository or pipeline. No performance threshold, OPcache change, sandbox reuse policy change or new cache service. Future performance budgets are tracked in issue #1.
