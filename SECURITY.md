# Security policy

## Report a vulnerability privately

Use [Report a vulnerability](https://github.com/rocker-code/m2t/security/advisories/new) to send a private report to M2T maintainers. Use this route for suspected credential exposure, unauthorized access to host files, cross-worktree data leaks or issues with the installer and published images. If you are unsure whether a bug has security implications, start here.

Do not open a public issue, discussion or pull request containing sensitive details. If a credential has been exposed, revoke or rotate it with the provider. Never send the credential itself.

## What to include

- The affected M2T version or commit and, if relevant, the image tag or digest.
- The component, expected boundary and observed impact. Identify which data or permissions were involved without including their contents.
- Minimal reproduction steps using a disposable project with synthetic data. Include relevant operating system, Docker and Magento versions.
- A short, redacted excerpt if needed. Omit `auth.json`, `.env`, `env.php`, private keys, customer data, full logs and unredacted CI artifacts.

## Versions and follow-up

Identify whether the problem affects a stable release, a prerelease or a checkout of `main`. Reports about older versions are welcome. If you can safely confirm the behavior on the latest stable release, include that result. There is no published backport schedule.

Use the private report for follow-up and coordinate disclosure with maintainers before publishing technical details. For ordinary bugs without security impact, use the [public bug form](https://github.com/rocker-code/m2t/issues/new?template=bug_report.yml).
