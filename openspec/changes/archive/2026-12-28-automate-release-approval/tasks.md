# Tasks

## 1. Qualification and privacy

- [x] 1.1 Extend `tests/installer/image_publication_test.py` with synthetic policy, baseline, artifact, review and remote state fixtures. Deny live write transports by default and record attempted effects.
- [x] 1.2 Extend `scripts/release-images.py` and package verification to reconcile fresh OCI, scan, license, notice and source coverage with a signed independent baseline and dated exceptions. Exercise B.
- [x] 1.3 Assemble checksummed recipient bundles and bounded chunks, validate capacity and retention inputs, and separate encrypted payloads and failure diagnostics in `scripts/release-evidence.sh`. Test decryption boundaries and redaction.
- [x] 1.4 Bind uploaded artifact IDs, hashes and expiry into the canonical manifest; test recovery and byte validation before use, including reused Minimum.

## 2. Authorization and delivery

- [x] 2.1 Split `runner-image.yml` roles and credential scopes; enforce protected tag, opt-in and live environment checks, safe summary and one approval with fresh comment verification. Test A/C and downstream job conditions.
- [x] 2.1a Verify the initiator, attempt requester and designated reviewer IDs and live effective admin rights at start, every retry, approval and before each write. Match the actual reviewer, reject environment bypass, check upstream rules and isolate fork checks with `persist-credentials: false`. Exercise F/G.
- [x] 2.2 Serialize release runs, verify decision before writes, implement append-only source delivery with complete anonymous readback, then reuse immutable publication checks. Test inaccessible sources and interruptions.
- [x] 2.3 Bind `smoke-released-search.sh` and `verify-consumer-search.py` observations to the approved fixture, manifest and attempt; require read-only installed proof and immutable readback. Exercise D.
- [x] 2.4 Extend promotion for draft discovery, note preservation, two verified assets, explicit release flags, stable channel comparisons and idempotent recovery. Exercise E including partial failures.

## 3. Operator proof

- [x] 3.1 Update `docs/installation-global.md` and `docs/wiki/Imagem-do-runner.md` with solo provisioning, combined authorization migration, private exceptions, source retention, approval code, expiry, suspension and stage-specific retry instructions. Review links and rehearse the runbook against fixtures.
- [x] 3.1a Document admin-only upstream creation, fork contributions and the direct, team, app and workflow `Contents: write` review for existing tags. Record unresolved independent access as an activation blocker pending owner resolution (G).
- [x] 3.2 Build the isolated read-only hosted rehearsal using the same approval checks and simulated writes. Verify it cannot reach production writers or secrets, even on manual dispatch.
- [x] 3.3 Run focused samples below before full installer and site discovery, workflow lint, relevant shell checks and required CI. Record exact SHA and sanitized evidence; preserve pending gates.
- [x] 3.4 With separate hosted authorization and prerequisites, demonstrate A and retry/rejection controls on the exact candidate. If unavailable report the blocker and keep activation disabled.

## Evidence matrix

Local proofs: `tests/installer/image_publication_test.py` covers A/C/F/G through `AuthorityTest` and `ImagePublicationTest`, B through `QualificationTest`, `SourceBranchTest` and `SearchManifestTest`, and D/E through `ConsumerSearchTest` and `DeliveryTest`. The delivery handoff records final-HEAD results for installer, site, benchmark, Bats, Docker smoke and lint.

3.4 unavailable path: hosted exercise A was **NOT RUN**. It requires the workflow on protected `main` after merge, separately provisioned rehearsal environments and explicit authorization. Hosted CI remains pending. Keep activation disabled until the hosted approval, rejection and retry exercise passes, protections are verified and the owner resolves independent publication access privately.

| ID / outcome | Boundary and focused sample | Required proof |
| --- | --- | --- |
| A / one wait | 2.1, 3.1–3.4: hosted initiating repository admin as reviewer, isolated environment, real review API, fake writes | Run URL, SHA, attempts, single wait and matching comment, automatic continuation with original hashes; rejection and retry cannot replay |
| B / private block | 1.2–1.4, 2.2: package tests and synthetic reports with new/changed risk, wrong subjects, stale scans, absent/untrusted baseline, unknown terms, expired decision, missing patch, failed anonymous chunk | Private reason, no leakage in logs/summary/assets; no binary write before complete source verification |
| C / authorization | 1.4, 2.1: workflow and installer tests for PR/main/manual, branch-only policy, bypass, denied API, opt-out, wrong reviewer/code, rejection, tag drift, stale gate, swapped/expired artifacts or changed digest | No early privilege or unauthorized effect, no rebuild; verify actual job permissions and dependency conditions |
| D / recovery | 2.2–2.4: inject failure after immutable writes, stale fixture/receipt, wrong live digest or unverified GraphQL; retry from summary | Channels and completion untouched until fresh approval and proof, original hashes and no conflicting copies |
| E / channels | 2.4: simulated GHCR and Releases API, racing versions, draft notes, missing/conflicting assets, prerelease, older stable, interrupted writes and repeat | Compare ordered effects and readbacks; bootstrap and site tests confirm exact selection and stable Latest; no rollback |
| F / upstream creation | 2.1a: read-only ruleset inspection and isolated non-admin creation and fork PR tests | Both creation rules cover `~ALL`, no exclusions, only `RepositoryRole` 5 `always`; protected `main` and immutable `v*` have no bypass. Deny every upstream name; allow read-only fork checks without exposed or persisted credentials |
| G / admin authority | 2.1a, 3.1a: simulate non-admin initiation or retry, mismatched IDs, role loss before approval or writes, unavailable permission evidence, environment bypass and an independent writer on an existing tag | No unauthorized privileged writes; access review identifies independent publication and blocks activation until resolved with owner |

Before broad runs verify checkout, test discovery, actual tool versions, fixture pins, disposable HOME and cleanup ownership. Before hosted work verify isolation, reviewer policy and simulated transports. Production fixture execution belongs to authorized publication. No release, tag, secret or settings mutation is a test prerequisite to perform implicitly.
