# Tasks

## 1. Verify and activate the host package

- [x] 1.1 Enforce the #139 catalog and complete #138 profile mapping in bootstrap and release packaging. Prove malformed references, missing profiles and swapped runners fail before execution in package and distribution tests (I3).
- [x] 1.2 Remove Docker probes and eager pulls from new packaged setup while preserving recipe checks and completion markers. Regenerate install.sh and update.sh from source; verify parity, shell checks and isolated install/repeat/update with absent Docker and a zero-call spy (I1).
- [x] 1.3 Preserve exact historical installer dispatch and atomic migration. Exercise historical eager pins, concurrent updates, interrupted switch, corrupt downloads, damaged reuse, rollback and state sentinels with prior CLI help and both skills checked (I2–I3).
- [x] 1.4 Update README, global installation and affected English agent/site guidance. Check examples against actual markers, Docker runtime prerequisites, historic behavior, migration and rollback with installer and site tests.

## 2. Verify managed images at use

- [x] 2.1 Provide and package the installed catalog reader, document its concrete path, inputs, output and failures for #141 in the operator handoff. Verify installed and tampered metadata fixtures including compatibility files and pair bindings (I3–I5).
- [x] 2.2 Move runner and Minimum identity checks into managed acquisition and reuse paths. Prove cold, warm, mismatch, redaction, override and checkout behavior; document php84 and verify only standalone exec can pull after help, version and read-only diagnostics (I4).
- [x] 2.3 Exercise installed project use after update with unrelated variant changes and warm required refs, then changed or missing required refs. Assert exact pulls, fresh resolution, no fallback and no pruning (I5).

## 3. Preserve consumer evidence

- [x] 3.1 Separate public smoke installation and anonymous image checks. Verify simulated success and denied pulls, historical behavior and fresh completion; document evidence stages and retain pending public status.
- [x] 3.2 Exercise cold installed candidate flow in release tests. Confirm installed CLI use, live php84 and Minimum identity, stale receipt rejection and full anonymous catalog readback remain required without publishing.
- [x] 3.3 After focused samples and environment preflight, run installer discovery, site and CLI suites and applicable repository checks. Record I1–I5 outcomes and distinguish local simulations from hosted evidence.

### Local validation

Policy and discovery matched the plan. Python 3.14, Linux amd64 Docker and Compose were available. Focused installer, packaging, site, release and runner-only Bats checks preceded discovery. Installer tests used temporary homes and simulated endpoints; Bats mounted the issue checkout read-only with stubbed CLI Docker calls.

- I1: both generated scripts, shell checks, absent Docker and zero calls passed.
- I2–I3: migration, historical eager dispatch, concurrent updates, corrupt packages, tampering, interruption and rollback passed. Supplemental simulations used both historical revisions' tagged files.
- I4–I5: standalone php84, installed project Git, Minimum, changed and warm references, label mismatches and denied pulls passed. An unrelated-only change used a separate installation sharing a warm store because an occupied coordinate rejects changed bytes.
- Discovery passed: 160 installer, 18 benchmark, 523 runner/CLI and 18 site checks. Four optional site analytics checks skipped without Playwright and Chromium. Hosted image validation, public availability and protected release evidence remain separate.
