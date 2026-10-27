## 1. Plan
- [x] Read baseline artifacts and current runner/benchmark configuration.
- [x] Scope OPcache as a separate experiment; preserve cleanup and local default.

## 2. Implement
- [x] Add opt-in environment setting, PHP configuration and Compose forwarding.
- [x] Add workflow choice and measured-process mode verification.
- [x] Document comparison procedure against the same application SHA.

## 3. Validate
- [x] Run CLI/report/static checks and add default/opt-in smoke assertions (48 CLI Bats, 4 Python tests, ShellCheck, Bash syntax, workflow YAML).
- [ ] Run image smoke checks in CI.
- [ ] Collect actual Magento benchmark with OPcache on and off after merge.

## 4. Installation failure follow-up
- [x] Inspect failed run 40449692071 and Magento DeploymentConfig reader/writer behavior.
- [x] Restore freshness protection and exclude mutable deployment configs from OPcache.
- [x] Add a real-OPcache regression with a cached control and same-mtime/size config rewrite.
- [x] Run report tests, ShellCheck and diff checks locally.
- [ ] Run Docker smoke regression in CI and repeat the actual Magento benchmark after merge.

## 5. Enable by default and publish
- [x] Align image, Compose, CLI validation and benchmark fallback defaults at 1.
- [x] Preserve M2T_OPCACHE_CLI=0 and test the image default active mode.
- [ ] Pass CI, merge the rollout PR and confirm GHCR publication.
