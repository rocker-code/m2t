# Project status

The [consumer CI guide](https://github.com/rocker-code/m2t/wiki/CI#verified-results) records Magento 2.4.9 unit success and negative cases with experimental `0.3.0-rc.4`. The [local installation checks](https://github.com/rocker-code/m2t/blob/main/docs/installation-global.md#local-checks-on-2026-12-24) describe a dated simulation. Neither certifies all Magento versions, suites or the default stable channel. Check [current availability](https://github.com/rocker-code/m2t/wiki/Installation).

At historical README revision `41f4fee`, the project reported 63 Bats tests and live checks for isolation, vendor cache, credentials, reset, collection, JUnit, interruption and configuration. At that time tasks 9.1–9.3 still called for two full concurrent suites, worktree comparison and systematic measurements. One attempt reached 85% without observed cross-interference before the development machine ran out of memory. That interrupted run establishes no full-suite pass.
