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
