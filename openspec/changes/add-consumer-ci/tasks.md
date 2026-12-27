# Tasks

## 1. Consumer example and local checks (#94 cases 1–4)

- [x] 1.1 Create `examples/github-actions/m2t.yml` with marked substitutions, trusted push, minimal checkout, isolated HOME, verified exact installation, PATH propagation and synchronous `m2t unit app/code/Vendor/Module/Test/Unit`. Reject an unset pin before download.
- [x] 1.2 Scope the Composer secret, enforce private file permissions, handle missing inputs without prompts and clean only owned resources on all exits while retaining the first error.
- [ ] 1.3 Add explicit preflight before installation and secret use. Extend the YAML step fixtures in `tests/ci/consumer_test.py` and check Linux amd64, Docker daemon, Compose v2 and Python 3 individually, including concise failure diagnostics and no subsequent download/test.
- [ ] 1.4 Report a positive executed count using private unit JUnit evidence and preserve the exact CLI exit. Extend offline step tests for a real-shaped report, missing/invalid evidence, zero executable cases, failed assertion, unmatched filter and skipped-only exit 64, cleanup alone failing and combined failures. Confirm only bounded results reach output.
- [ ] 1.5 Run `python3 -B tests/ci/consumer_test.py` with PyYAML, Bash and jq. Recheck syntax, trusted trigger, permissions, installer completion/identity, PATH, no dump, absent/malformed secret, sentinel privacy, modes, scoped cleanup and foreign state. Run the installer suite from CONTRIBUTING.md.
- [ ] 1.6 Check the unit credential boundary with fixture-only tests (extend `tests/cli/unit.bats` where needed). After design preflight run `tests/run.sh tests/cli/unit.bats tests/cli/vendor.bats tests/runner/unit.bats`. Verify missing auth fails before vendor lookup, assertion status survives and EMPTY/SKIP return 64. Retain real smoke obligations below.

## 2. Guidance and discovery (#94 case 5)

- [ ] 2.1 Rewrite `docs/wiki/CI.md` in English. Check the README and Wiki index links and preview the copy instructions against the single YAML: `.github/workflows/`, substitutions, trust, secret even on warm hits, runner tools/resources, `m2t init --json`, review and commit `.m2t/config.json` and `.m2t/templates/env.php.template`, suite inputs and missing-file diagnostics.
- [ ] 2.2 Verify `magento_root`-relative unit paths, count, setup vs CLI statuses (0, assertion failure, 64 and 70), cleanup and pending status against the example and CLI. Check alternatives `m2t test app/code/Vendor/Module/Test/Integration` and `m2t graphql <path>` against their own inputs and teardown. Require compatible synthetic SQL only for GraphQL. Distinguish illustrative, simulated and observed results.
- [ ] 2.3 Complete visible copy and accessible link names in `scripts/site/index.html` and all 16 catalogs. Adapt `test_ci_links` to the current route inventory, retaining main's completeness checks. Run `python3 scripts/site/render.py`, `python3 -B -m unittest discover -s tests/site -p '*_test.py'` and verify repeat generation is unchanged. Check both destinations per route, prompts and navigation.
- [ ] 2.4 Review the static block with keyboard at 1440×900 and 390×844 across locales. Follow both links, verify visible focus, wrapping, direction and no clipping or overflow. Retain representative desktop/mobile captures including Arabic and Hebrew for the PR.

## 3. Release-dependent acceptance (#94 cases 1–5)

- [ ] 3.1 Confirm an approved public release with assets, set its exact literal version and rerun local checks. Verify anonymous official installation, active version/revision, PATH and both image pulls by digest on clean GitHub-hosted Linux amd64. Keep blocked tasks open while prerequisites are absent.
- [ ] 3.2 In an authorized trusted Magento repository copy the example with documented substitutions. Prove a positive executed count and exit 0 without GraphQL dump, then a failed assertion and a cold missing-secret failure on Actions. Confirm stage, actual status, job conclusion, cleanup and safe output for each.
- [ ] 3.3 Smoke the installed CLI and workflow test step separately with an unmatched filter and a skipped-only fixture. Verify both fail with 64 after cleanup. Exercise the installed unit CLI without the fixed auth file cold and after a confirmed compatible warm hit as in design row 4b. Check exit 70 both times, unchanged cache, no prompts, no PHPUnit and no leaks.
- [ ] 3.4 Collect the sanitized PR evidence in the design matrix, including runner/resources, version, revision, both anonymous pulls, suites, counts, observed exits, cleanup, run references, link checks and desktop/mobile captures. Update claims only for proven outcomes, preserve independent distribution warnings and recheck guidance, generation and affected tests on the revised candidate.
