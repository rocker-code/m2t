# Design

## Context

At `2dedfc9`, `tests/run.sh` builds `m2t-runner:dev`; `runner-image.yml` builds `m2t-opensearch:ci` on the same worker. GitHub reports the check as `test`. `tests/installer/image_publication_test.py` guards the read-only job and the separate `prepare` → `publish` → `prove-consumer` → `promote` flow.

## Goals / Non-Goals

Keep the existing Docker worker, check identity and test coverage. Give reviewers one decision over three independent outcomes. Keep candidate policy separate from tag evidence and operator risk decisions.

## Decisions

1. **Collect locally.** Append a step to `test` for `pull_request` or a `push` to `refs/heads/main`, allowing collection after earlier failures unless cancelled. Preserve prior failures. Keep `contents: read`, disable persisted checkout credentials and reuse the exact `aquasec/trivy:0.70.0` digest in `prepare`. A separate job would require image transfers or rebuilds. A Python helper runs `fs` on the read-only checkout with `vuln,secret,misconfig,license` (including Dockerfiles), then `image --input` with `vuln,secret,license` on each locally inspected and saved image. Enable full license discovery. Use one private archive at a time, with no Docker socket or remote image fallback.

2. **Collect before filtering.** Use JSON with findings exit code zero, all severities and unfixed findings. Run outside the checkout with controlled configuration and an empty scanner ignore file. Prevent alternative suppressions, including repository config, legacy ignore files and supported inline ignore directives in scanned infrastructure. Record each process outcome independently, continue on target errors, then validate and summarize before returning the aggregate status. No `continue-on-error` on the gate.

3. **Verify the producer contract.** Require a fresh successful scan, one schema-2 object, matching `ArtifactType` (`filesystem` or `container_image`), expected checkout `ArtifactName` or inspected `Metadata.ImageID`. Trivy [omits empty lists](https://github.com/aquasecurity/trivy/blob/v0.70.0/pkg/types/report.go): accept absent or empty `Results`, package-only results and omitted finding arrays within valid envelopes. Reject null or mistyped lists, malformed results or records, missing IDs, duplicate keys and mismatches. Missing severity or fix is valid. Count every finding across all results, independently of display limits. Leave the release job's nonempty-results check intact.

4. **Match locally.** Trivy's [YAML format](https://github.com/aquasecurity/trivy/blob/v0.70.0/docs/guide/configuration/filtering.md) permits missing justification and expiry. Its [license filter](https://github.com/aquasecurity/trivy/blob/v0.70.0/pkg/result/filter.go) passes name and file path only. Use the root `.trivyignore.yaml` exclusively in the helper, with Trivy's category lists, `id`, `statement`, `expired_at`, single literal `paths` entry for a path, and documented M2T fields `target` (`checkout`, `runner`, `search`) and `package` for exact package name. Never feed these extended entries to native filtering.

   | Section / JSON list | Exact ID | Required scope within the selected scan |
   | --- | --- | --- |
   | `vulnerabilities` / `Vulnerabilities` | `VulnerabilityID` | `PkgName` and applicable `PkgPath` or lockfile `Result.Target` |
   | `secrets` / `Secrets` | `RuleID` | File `Result.Target` |
   | `misconfigurations` / `Misconfigurations` | `ID` | File `Result.Target` |
   | `licenses` / `Licenses` | Whole `Name`, including compound expressions | All populated `PkgName` and `FilePath` fields: [OS package, application or loose file](https://github.com/aquasecurity/trivy/blob/v0.70.0/pkg/scan/local/service.go#L290-L365) |

   Match all dimensions literally and together. Never use a result group label such as `OS Packages` as a file path. Missing or ambiguous scope cannot authorize suppression. With a safe YAML parser, validate the whole file before matching: one mapping, known keys and types, no duplicate keys, glob scopes, blank IDs or whitespace-only statements. Start with an empty mapping. Validate the original date spelling and calendar value; compare one UTC decision time against midnight at the start of the date. Any invalid entry fails CI and disables all exceptions. Humans review the risk rationale.

5. **Decide by category.** Count every license as a warning before matching. List matched license exceptions and expiry dates separately without subtracting warnings. Only unexcepted vulnerabilities, secrets and misconfigurations block on findings. Operational errors and invalid rules, including expired license entries, always fail the check.

6. **Limit disclosure.** Capture scanner output and errors privately outside the checkout and clean up on success and failure. Upload nothing. Write counts and bounded safe examples to `GITHUB_STEP_SUMMARY`, separating applied IDs and expiry dates, unresolved findings, warnings and target errors. Allowlist short identifiers and fixed versions, use static remediation hints and safe placeholders, and neutralize Markdown and workflow commands. Never echo report data wholesale, paths, secret matches, code, free text (including custom license excerpts in `Name`), statements, parser errors or stderr. Fail if reporting fails.

## Risks / Trade-offs

- Image exports, full license scans and database downloads cost disk and time. Reuse a job-local scanner cache; keep existing lint, installer, benchmark, Bats, smoke, PHP and Compose checks unchanged.
- Existing security findings can make the first run red. Report the blocker for remediation or separate owner review. Do not seed exceptions, create a baseline or weaken the gate to obtain a passing run.

## Verification matrix

| Issue ID | Boundary and proving check | Evidence |
| --- | --- | --- |
| 1 | Extend `image_publication_test.py` to check event guards, permissions and build reuse. Inspect authorized fork PR and `main` Actions runs for all targets, actual check name, safe output and no publication. | Pending; record hosted SHA and run separately |
| 2 | New `tests/installer/trivy_ci_test.py`: isolate LOW unfixed vulnerability, UNKNOWN secret and unrated misconfiguration. Each fails with three targets visible. Licenses alone pass with warnings on all targets. Check dummy secrets, excerpts and hostile fields never reach either stream or summary. | Pending |
| 3 | Test exact scope across targets, categories, IDs, paths and packages. A valid match passes with expiry; a second out-of-scope security finding fails. Use sanitized pinned scanner output for all mappings, including OS, application and file licenses. Same license on two packages: one exception, two warnings. | Pending |
| 4 | Reject missing or blank statement, missing, malformed or impossible date, broad or incomplete scope and alternate suppression; invalid policy grants nothing. An invalid or expired license entry also fails. | Pending |
| 5 | Fixed clock immediately before and at UTC expiry: same file passes then fails. | Pending |
| 6 | Drive the helper with stubbed Docker: valid empty forms pass; missing image, scanner error even with output, missing, malformed or mismatched report fail visibly while later targets run. Check cleanup and diagnostic privacy. | Pending |
| 7 | Reuse publication tests and review the tag/manual workflow diff against `2dedfc9` for unchanged exact-image scans, encryption, approvals, permissions and dependencies. No publication. | Pending |
