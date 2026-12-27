# Tasks

## 1. Consumer example and offline checks (#94 cases 1–3)

- [x] 1.1 Create `examples/github-actions/m2t.yml` with marked substitutions, trusted push, minimal checkout, isolated HOME, verified exact installation, PATH propagation and synchronous `m2t unit app/code/Vendor/Module/Test/Unit`. Reject an unset pin before download.
- [x] 1.2 Scope the Composer secret, enforce private file permissions, handle missing inputs without prompts and clean only owned resources on all exits while retaining the first error.
- [x] 1.3 Validate workflow syntax, triggers and permissions. Exercise the actual step scripts offline with fake installer and CLI, isolated files and sentinel JSON. Check PATH, success without dump, bad install/identity, failed assertion, missing/malformed secret, cleanup failure, foreign state preservation and no disclosure.

## 2. Guidance and discovery (#94 case 4)

- [x] 2.1 Write `docs/wiki/CI.md`, link from `Home.md` and README, and reference the single YAML. Cover copying into `.github/workflows/`, replacements, runner resources and tools, trust, secret, `m2t init --json`, review and commit `.m2t/config.json` and `.m2t/templates/env.php.template`, suite inputs and diagnostics.
- [x] 2.2 Show relative unit paths, illustrative three-pass exit 0, failure handling, `m2t test app/code/Vendor/Module/Test/Integration` and `m2t graphql <path>` with synthetic SQL, suite-specific setup and cleanup. Label validation pending.
- [x] 2.3 Extend `scripts/site/index.html` and en, pt-BR and es catalogs with accessible feature links. Regenerate `site/`, extend and run `tests/site/render_test.py`, check clean regeneration, prompts and destinations, then review keyboard focus and layout at 1440×900 and 390×844 in each locale.

## 3. Hosted acceptance (#94 cases 1–4)

- [ ] 3.1 Confirm an approved release with assets, set its exact version and rerun local checks. Verify anonymous official installation and both digest pulls on a clean Linux amd64 runner. Leave this group open while prerequisites are absent.
- [ ] 3.2 In an authorized trusted Magento repository copy the example with documented replacements. Prove a nonempty green unit run without GraphQL dump, a red assertion and a cold missing-secret preparation failure. Confirm stage, status, cleanup and safe output for each.
- [ ] 3.3 Record sanitized runner/resources, version, revision, image identities, suites, counts, exits and run references for the PR. Update guidance only for observed results, preserve independent distribution warnings and recheck links, localized pages and generation.
