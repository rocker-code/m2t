# Global M2T installation

Install the CLI, scripts, Compose definitions and M2T skill once per Linux user. Worktrees retain their separate environments.

Both scripts select the latest approved stable release by default. Check `m2t --version` after each action. See the [anonymous installation results](#anonymous-installation-and-update).

Use Linux amd64, Bash, Python 3, Git, curl, `flock` and coreutils (`mktemp`, `tail`, `readlink`, `realpath`, `sha256sum`, `timeout`). Public distribution requires no GitHub CLI, token, registry login or Composer credentials. Catalog packages install without Docker, PHP, Composer or a Magento project. Runtime commands and historical installers require Docker Engine (Linux amd64), daemon access and Compose v2.

For OpenCode or Codex use the [setup prompts](https://github.com/rocker-code/m2t/blob/main/README.md#getting-started). Inspect `command -v m2t` and `$HOME/.local/bin/m2t` first. Report an existing version without updating; ask before installing if absent. Only update on request and report both versions.

Install from the terminal:

```sh
curl -fsSL https://m2t.run/install.sh | sh
```

Update manually:

```sh
curl -fsSL https://m2t.run/update.sh | sh
```

Without `pipefail` an empty transfer can exit zero. Require successful exit, a fresh `m2t: install complete` or `m2t: update complete` and working `m2t --help`. Both paths must resolve to `skills/m2t-integration-tests/scripts/m2t` under `${XDG_DATA_HOME:-$HOME/.local/share}/m2t/active`. Match its `manifest.json` version and revision to the message and expected release. Stop for recovery on conflicts, broken links or unknown versions. If confirmation is missing, check availability and use the verified download. Start a new agent session. Magento setup and a first existing unit test are optional; obtain permission before creating project files.

## Verified download before execution

Install the CLI and OpenCode and Codex skill:

```sh
(
  umask 077
  d=$(mktemp -d) || exit 1
  trap 'rm -rf "$d"' EXIT
  trap 'exit 1' HUP INT TERM
  code=$(curl -qfs --proto '=https' --max-time 60 --max-filesize 131072 -o "$d/script" -w '%{http_code}' https://m2t.run/install.sh) || {
    status=$?; echo 'm2t: download failed; check network and retry later' >&2; exit "$status"
  }
  [ "$code" = 200 ] && [ -s "$d/script" ] && [ "$(tail -n 2 "$d/script")" = '# m2t-install-complete
}' ] || {
    echo 'm2t: incomplete script; retry later' >&2; exit 1
  }
  sh "$d/script"
)
```

Update explicitly using the external script:

```sh
(
  umask 077
  d=$(mktemp -d) || exit 1
  trap 'rm -rf "$d"' EXIT
  trap 'exit 1' HUP INT TERM
  code=$(curl -qfs --proto '=https' --max-time 60 --max-filesize 131072 -o "$d/script" -w '%{http_code}' https://m2t.run/update.sh) || {
    status=$?; echo 'm2t: download failed; check network and retry later' >&2; exit "$status"
  }
  [ "$code" = 200 ] && [ -s "$d/script" ] && [ "$(tail -n 2 "$d/script")" = '# m2t-update-complete
}' ] || {
    echo 'm2t: incomplete script; retry later' >&2; exit 1
  }
  sh "$d/script"
)
```

Both scripts request GitHub Latest by default and require an approved stable release. Older releases without packages are incompatible. Prereleases require an explicit version.

For [experimental 0.3.0-rc.4](https://github.com/rocker-code/m2t/releases/tag/v0.3.0-rc.4), replace `sh "$d/script"` in the install block with `sh "$d/script" --version 0.3.0-rc.4`. Use only disposable development and test environments with trusted projects and dependencies. The [CI example](wiki/CI.md) obtained that version and both images anonymously on a clean GitHub runner. Stable verification remains separate.

These blocks download over HTTPS into a private directory. The final marker and closing brace detect truncation without authenticating authorship. Even in a short pipe the shell needs that last brace to invoke installation. Trust in the domain and publisher is essential. The script queries one `rocker-code/m2t` release, resolves the tag to a commit and checks approval and package by asset ID. Redirects are restricted to HTTPS GitHub asset hosts. Updates are manual.

Catalog setup verifies the CLI, skills, recipe, compatibility matrix and all nine image references without contacting Docker. Reported digests identify the defaults. Installation starts no services. Use `m2t --help`, `m2t --version` or `m2t doctor` without downloading images. The next execution resolves its required images again, verifies local matches and downloads missing digests only. No automatic pruning occurs. Standalone `m2t exec -- php -v` defaults to `php84` (PHP 8.4) alone. On failure check daemon access, connectivity and release availability, then retry the command. A mismatched image stops execution.

## Files and discovery

| Destination | Contents |
| --- | --- |
| `${XDG_DATA_HOME:-$HOME/.local/share}/m2t/versions/` | Packages by commit and digest, including older versions |
| `${XDG_DATA_HOME:-$HOME/.local/share}/m2t/active` | Atomic active version pointer |
| `$HOME/.local/bin/m2t` | Stable CLI link |
| `${XDG_CONFIG_HOME:-$HOME/.config}/opencode/skills/m2t-integration-tests` | Global OpenCode skill |
| `$HOME/.codex/skills/m2t-integration-tests` | Global Codex skill |
| `${XDG_CONFIG_HOME:-$HOME/.config}/opencode/skills/m2t-setup` | OpenCode project setup (from 0.4.4) |
| `$HOME/.codex/skills/m2t-setup` | Codex project setup (from 0.4.4) |

With 0.4.4 or later installed, open your Magento project in a fresh agent session. Paste:

> Use the m2t-setup skill to configure m2t for this project.

If missing, confirm the active release with `m2t --version`, check both skill links for your agent against the matching directories under `active/skills/`, and restart the session. Check for conflicting project skills. The verified update registers both skills without a separate download. Use [manual configuration](wiki/Configuration.md) on older versions.

XDG paths must be absolute. If needed, use `export PATH="$HOME/.local/bin:$PATH"`, run `m2t --help` and start a new agent session. The installer reports the absolute path without changing startup files. It serializes installations and checks help and package completeness before switching `active`. Existing processes keep their previous resources. Projects, hooks, caches, run records and third-party skills remain unchanged.

`M2T_RUNNER_IMAGE` retains runtime precedence. Installation and update always validate the paired default without changing or storing the override. Development checkouts can build the local runner; installed packages omit `runner/`.

## Release format (v1)

Two required assets for `v<version>`:

* `m2t-<version>.tar.gz`: regular files `install.py`, `distribution.py`, `LICENSE`, `NOTICE`, `docs/git/README.md`, `skills/m2t-integration-tests/`, `skills/m2t-setup/SKILL.md` and `distribution.json`. Fields: `schema: 1`, `version` without `v`, full commit `revision`, GHCR digest references `runner` and `search`, `recipe` and `files`. Each `files` key names another file with byte `size`, integer `mode` (420 or 493 for 0644 or 0755) and hexadecimal `sha256`.
* `m2t-release.json`: approval with `schema: 1`, `tag` including `v`, `revision`, `runner`, `search` and `package` (`name`, compressed byte `size` and `sha256`). Use the Linux amd64 search manifest for `search`; keep the provenance index separately. Exclude CI and fixture data.

Both API SHA-256 digests are required. Publisher trust depends on HTTPS and account control; there is no independent signature.

## Inventory and redistribution rights

[MIT](../LICENSE) covers first-party code. Collective attribution follows skill metadata `author: rocker-code`, `license: MIT` and contributor history since `a149d8b` (2026); see [#77](https://github.com/rocker-code/m2t/issues/77). Keep `LICENSE` and `NOTICE` in the package and runner `/m2t/`. Review sources and both Dockerfiles each release:

* Host: Python installer, CLI, both skills, libraries, Compose YAML, test template and search recipe. Uses host tools. No third-party binaries identified. Verify the allowlist excludes caches, credentials, dumps, fixtures, runner sources and other skills.
* Runner: Debian Bookworm slim, PHP 8.4 CLI with OPcache, Magento extensions, PhpRedis 6.4.0, Composer 2, certificates, MariaDB client, procps, rsync, Git, OpenSSH, tar, unzip, tini, curl, file, patch, xz, bzip2 and dependencies. Check `/usr/local/share/doc/php/` including `Zend/`, `redis/` and `redis/liblzf/`, Composer PHAR `LICENSE` and bundled library credits.
* Search: Ubuntu 24.04, certificates, curl, OpenSearch Minimum 3.10.0 (Apache-2.0), libraries and bundled JDK. Keep `LICENSE.txt`, `NOTICE.txt` and `jdk/legal/`. Record `jvm.options` and `opensearch.yml` changes. Check exact JDK terms including GPL, applicable Classpath exceptions and third-party components.

Before tagging, identify applicable terms for actual binaries, dependencies and changes. Check `/usr/share/doc/*/copyright`, preserve notices and verify contribution rights. Where required supply corresponding source, patches and build instructions or a valid offer where permitted. Assign responsibility, an accessible channel and retention period; test recipient access and maintain it for the required term. Stop and consult the rights holder if uncertain. Exclude private data from layers and packages.

Release vulnerability and license scans remain deferred. Integrity checks including SPDX and SLSA subject binding to Linux amd64 manifests establish neither builder identity, component safety nor redistribution permission. PR and main checks remain independent.

## OpenSearch Minimum recipe

`skills/m2t-integration-tests/search/` packages OpenSearch Minimum 3.10.0 Linux amd64 as `3.10.0-m2t.2`. Preserve the immutable `3.10.0-m2t.1` tag. Compare `archive.sha512` to the [upstream checksum][opensearch-checksum] for the [archive][opensearch-archive]. The Dockerfile pins Ubuntu 24.04 by amd64 manifest digest and checks the fixed package versions for [glibc](https://ubuntu.com/security/CVE-2026-136270) and [shadow](https://ubuntu.com/security/CVE-2026-150246).

After archive verification, the recipe updates only `transport-grpc`'s Guava and failureaccess JARs for [CVE-2026-102554](https://github.com/advisories/GHSA-xxph-c9ww-hj94), following [OpenSearch #23529](https://github.com/opensearch-project/OpenSearch/pull/23529). To reproduce the SHA-256 pins, download `guava/33.8.0-jre/guava-33.8.0-jre.jar` and `failureaccess/1.0.3/failureaccess-1.0.3.jar` under `com/google/guava/` from both [Maven Central](https://repo.maven.apache.org/maven2/) and its [Google mirror](https://maven-central.storage-download.googleapis.com/maven2/). Run `sha256sum` on each copy and compare both results to the Dockerfile. The final stage carries the bundled JDK and notices. Test locally without publishing:

```sh
docker build --platform linux/amd64 -t m2t-opensearch:dev skills/m2t-integration-tests/search
docker run --rm --entrypoint dpkg-query m2t-opensearch:dev -W libc-bin libc6 login passwd
tests/search-image-smoke.sh m2t-opensearch:dev
tests/search-image-smoke.sh --checksum-failure
```

Smoke uses an isolated network and fresh dedicated volume. This test-only node has no Security plugin or published ports. Each sandbox owns its node.

[opensearch-archive]: https://artifacts.opensearch.org/releases/core/opensearch/3.10.0/opensearch-min-3.10.0-linux-x64.tar.gz
[opensearch-checksum]: https://artifacts.opensearch.org/releases/core/opensearch/3.10.0/opensearch-min-3.10.0-linux-x64.tar.gz.sha512

The package revision binds runner and `ghcr.io/rocker-code/m2t-opensearch` digests. Missing pairs or recipe mismatch preserve the active version. Installation validates the package and image without starting a node.

After tests, package and OCI index checks, stable and prerelease workflows publish immutable runner tags (`:<version>` and `:sha-<short-sha>`) and the search recipe tag. An isolated read-only consumer installs the exact candidate, exercises search via the installed CLI and checks the running Minimum digest. Failure blocks promotion. Revalidation must preserve conflicting tags. Only verified stable versions can advance runner `:<major>.<minor>` and `:latest`; prerelease promotion neither reads nor changes them. Search has no `latest`.

### Release operator handoff

Run `bash tests/image-variants.sh` from a clean checkout to validate the selected
Linux amd64 images without publishing. Export the printed `VALIDATED_RUNNER` value
before `tests/run.sh` to reuse PHP 8.4. Local tags include the variant, revision
and input fingerprint. Manual builds use `--build-arg PHP_MINOR=8.3` (or 8.4, 8.5)
and `tests/image-smoke.sh IMAGE 8.3` with the corresponding minor.

Before publishing a policy revision 2 package, deploy both regenerated bootstrap
scripts and verify their public bytes. Older readers reject the new policy.
Approval and distribution manifests retain schema 1. The scripts check the
approved version and full tag commit before accepting a catalog and policy.

Inside `m2t-<version>.tar.gz`, `skills/m2t-integration-tests/scripts/lib/image-catalog.json`
is generated from the tagged matrix. Verify the approval's package size and SHA-256,
then `distribution.json` size, mode 0644 and SHA-256 for the catalog member. Require
exact UTF-8 JSON keys: integer `schema` 2, `version` without v, `revision` matching the
tag's full lowercase commit, integer `matrix_revision` 2 and `images`. Reject duplicate
keys. Each selected ID occurs once with exactly `platform` (`linux/amd64`) and `ref`
(`repository@sha256:` followed by 64 lowercase hex digits).

`php83`, `php84`, `php85` identify distinct `ghcr.io/rocker-code/m2t-runner` indexes;
`opensearch3` identifies the `ghcr.io/rocker-code/m2t-opensearch` runtime. Match
php84 and Minimum to the approved pair. Use the exact `UPSTREAM` child manifests
in `scripts/distribution.py` for `mariadb118`, `mariadb123`, `rabbitmq43`, `valkey81`
and `valkey9`. Review pin changes against the official Linux amd64 indexes.
Expected for new packages: `schema=2 matrix_revision=2 platform=linux/amd64 verified=9/9 legacy=php84,opensearch3`.

Only `0.4.3` at `bbb322105900cb0480b5aab035828d6e147677a6` uses the full
schema 2 catalog with `matrix_revision` 1 and policy schema 1 revision 1.
It still installs without Docker. An explicit update to a revision 2 package
enables [base matching](../skills/m2t-integration-tests/compatibility.md)
without changing `.m2t` files. To roll back, use `sh "$d/script" --version 0.4.3`
in the update block. This restores exact fixture matching. If verification fails,
preserve the active installation and check its files before retrying.

### Installed reader for project initialization

Deploy both regenerated bootstrap readers before distributing a catalog package. Resolve `active` once per command to `versions/<revision>-<php84 digest hex>`; pin that directory for the command's lifetime. The suffix alone cannot establish package identity. Example for an installed catalog release:

```sh
package=$(realpath -e "${XDG_DATA_HOME:-$HOME/.local/share}/m2t/active") || exit 1
python3 -IB "$package/skills/m2t-integration-tests/scripts/lib/image_catalog.py" "$package" php84
```

`image_catalog.read(package, image_id)` takes the resolved `Path` and one matrix image ID and returns `{"ref": "repository@sha256:…", "platform": "linux/amd64"}`. The command emits that JSON without Docker. Unknown IDs or invalid metadata raise `ValueError` (command exit 78). Stop and restore a verified release. The reader checks `manifest.json`, `manifest.sha256`, the package coordinate, inventory hashes for the verifier, `image-catalog.json`, `compatibility.json` and recipe inputs, and both `runner-image` and `search-image`. Local checks detect accidental damage; they rely on the original verified installation and a trusted user account.

Additional runners use `:php83-<version>`, `:php83-sha-<short-sha>` and the
corresponding `php85-` tags. Only php84 has unqualified tags and stable aliases.
Retry an interruption from the same run's original encrypted package and all four
layouts. Never replace a conflicting coordinate. Each retry needs fresh installed
consumer evidence. If any anonymous pull fails, withhold completion. After
promotion repeat all nine pulls and both asset downloads. Failed public readback
means delivery remains incomplete; investigate access and retry the original bytes.

An administrator creating a protected tag authorizes publication. Installer approval means verified `m2t-release.json` for that authorized version. Only tag reviewed, trusted revisions including privileged workflow code and scripts.

#### One-time setup and migration

1. In **Settings → Rules → Rulesets**, audit effective rules, inheritance, exclusions and bypass actors. Require active administrator-only creation bypass without exclusions for [all branches](https://github.com/rocker-code/m2t/settings/rules/30749646) and [all tags](https://github.com/rocker-code/m2t/settings/rules/30649001). [Block updates and deletion](https://github.com/rocker-code/m2t/settings/rules/30648951) of `refs/tags/v*` without bypass. External contributions use fork branches and PRs to `rocker-code/m2t`. Require `test`, read-only fork tokens and no secrets. Fork tags, PRs, main merges and manual runs cannot publish through this workflow.
2. Audit direct grants, teams, apps, tokens, environments, other workflows, package access and rerun privileges. Restrict recovery to admins. For any independent publication route (including existing tags) or incomplete audit, privately record exposure, block activation and consult the owner. Repeat after changes. The workflow checks protection and target, without inspecting actor permissions or bypass lists.
3. Allow repository `GITHUB_TOKEN` to publish GHCR and Releases. Confirm public anonymous access to both packages and release assets. Restrict these environments to `v*` tags without delays or manual approvals. Use disposable Linux amd64 runners. Never expose secrets to variables, forks or validation jobs.

   | Environment | Secrets and role |
   | --- | --- |
   | `release-build` | None; produces two encrypted artifacts. |
   | `release-images` | `M2T_PACKAGE_KEY`, `M2T_IMAGES_KEY`; writes images. |
   | `release-consumer` | `M2T_PACKAGE_KEY`, `M2T_FIXTURE_REVISION` (initialized full SHA), `M2T_BENCHMARK_TOKEN` (read-only `rocker-code/m2t-magento-fixture`) and read-only `COMPOSER_AUTH`. |
   | `release-complete` | `M2T_PACKAGE_KEY`; writes the Release. |
   | `release-aliases` | None; writes eligible aliases. |

4. Set `M2T_PACKAGE_PUBLIC` and `M2T_IMAGES_PUBLIC` to distinct ASCII OpenPGP public keys; keep corresponding ASCII automation-ready private keys in the secrets above. Set `M2T_RELEASE_TOOLS` JSON with `buildx` and `skopeo` (hex SHA-256 of reviewed Ubuntu 24.04 executables) and `buildkit` (reviewed `moby/buildkit@sha256:<digest>`). Set `M2T_FIXTURE_DIGEST` to hex SHA-256 of compact UTF-8 `["rocker-code/m2t-magento-fixture","<sha>"]` without newline. Review pins after runner upgrades and retain keys and artifacts through recovery.
5. Preserve old `release` environment protections. Legacy workflows require `combined-v1` and valid approval even after reviewer removal. Rehearse with **Simulate release delivery** or `python3 -B -m unittest discover -s tests/installer -p '*_test.py'` using simulated GitHub, GHCR and writes. After review, setup and reconciliation of earlier runs, enable repository variable `M2T_RELEASE_MODE=tag-v1` for future tags. Missing or legacy mode disables this path. To pause, disable it **and cancel** queued and running jobs that may retain previous values.

#### Publication and recovery

After setup, push a new protected SemVer `v<version>` compatible with OCI tags (no `+` metadata). `v0.3.0` remains excluded. Delivery serializes through anonymous readback. The [Actions queue](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency) holds up to 100 pending runs and cancels new arrivals when full. Check capacity before consecutive pushes; order may vary.

The workflow validates event, revision, tag and artifacts and reuses identical images. Minimum requires matching recipe tree, upstream checksum, labels and digests. Installed GraphQL proof precedes Release completion and promotion. Preserve draft notes. Select prereleases explicitly. A newer channel prevents advancing either alias or GitHub Latest.

* Before a successful build fix the cause and rerun the failed job in the original run. Afterwards **never rerun all jobs**: recovery needs original IDs and outputs.
* Retry `publish` for missing images. For consumer or subsequent failures rerun `prove-consumer` in the same run with dependents. Earlier proof cannot authorize new writes. Recovery compares tags, digests, draft and asset bytes, fills gaps and avoids channel rollback. Escalate conflicts, changed tags or pins and expired or missing artifacts to the owner. Never move tags, replace versions or delete publications for recovery.
* The final job installs the exact version anonymously in a clean environment, downloads both required assets and pulls both images by digest. Failure means incomplete delivery even after writes. Check public access and resume as above. Keep secrets, fixture details and raw logs private. Exact-version verification leaves the independent two-script, two-version check below outstanding.

### Retire Full sandboxes

After Minimum validation inventory managed Full instances by Docker context, worktree, scope and GraphQL token. Verify ownership and inactivity. Preview each disposable target:

```sh
m2t --worktree "$worktree" down --scope integration --dry-run
m2t --worktree "$worktree" down --scope graphql --sandbox-id "$token" --dry-run
```

Omit the token only for a confirmed default selection. Repeat the approved command without `--dry-run` and confirm (`--yes` without a TTY). This deletes private data including the database. Record outcomes and preserve busy or uncertain selections. Tests do not automatically retire sandboxes. Next `m2t test` or `m2t graphql` prepares fresh Minimum data. A new worktree or GraphQL token is also possible.

## Failures, migration and recovery

On a conflicting file, directory or link, inspect the reported path. Move or remove only the intended obsolete entry and retry. Preserve whole skill directories. Failed download, publication or validation preserves `active`; failed activation rolls back newly created links.

To upgrade a supported single-runner installation, use the verified update above, require a fresh `m2t: update complete`, and check the active manifest, `m2t --help` and both skill links per agent. Older versions, projects, sandboxes and caches remain in place. For deliberate rollback, use the verified update block with `sh "$d/script" --version 0.3.0-rc.4` when available. Exact approved historical releases `0.3.0-rc.4` and `0.4.2` run their original installers, including Docker checks and eager pulls of both images. Missing metadata cannot select historical mode.

These pins and `0.4.3` contain only the execution skill. Use the current verified scripts: after the original installer switches `active`, the bootstrap retires only matching managed setup links in the selected configuration. If interrupted after the switch, the CLI can work while setup links remain broken. Check the exit, active version and destinations. Retry the same verified pin to finish cleanup or explicitly update to restore both skills. Preserve foreign entries and reopen the project in a fresh session.

Never edit installed files or repoint links to bypass verification. Reinstallation validates manifests and bytes before reuse. Regenerable regular `__pycache__/*.pyc` files within official skill directories are preserved; symlinks, resource changes and other extras are rejected. `manifest.sha256` detects accidental inventory changes. Legacy migration checks Git blob hashes from the old manifest. Restore intact files before retrying with damaged manifest or `runner-image`; global CLI never substitutes a moving tag.

## Evidence and limits

### Historical single-runner checks on 2026-12-24

With simulated transfers and Docker:

* D1 passed: credential-free installation, two digest pulls, real help and the execution skill in both agent locations.
* D2 passed: second version, repetition and concurrency with two worktrees and accessible old resources.
* D3 passed: incomplete transfer, API limit, invalid package, second image failure, interruption and conflict preserved installation. Recovery and rollback verified.
* D4 passed: initialized project without Composer file returned 70 with specific private diagnostics. Pull failure had separate guidance.

Passed: 88 installer, 18 benchmark and 485 runner/CLI Bats tests. Simulation rejected an update stuck on the pin. Release checks blocked unapproved registry writes and recovered package and OCI layouts from encrypted artifacts. Both entry points passed `sh -n`, `dash -n` and ShellCheck. `actionlint` passed with the Blacksmith label configured. Local image and Compose checks passed. This run excluded tag jobs, release image scans, authenticated candidate proof and publication.

### Pages check

At [da32451](https://github.com/rocker-code/m2t/commit/da32451ce0e52acfdb18e3828d393728b4858aab), both public scripts returned HTTP 200 and matched the generated files. SHA-256: `b1778fb5a26118da2f3d3c39c4b46b7003205f3a00734f05b70725c0c75b99c2` (install) and `cf74576951a7372edde7d60fefcb5d46e9634bc482954a64318d817865477a57` (update).

From a clean checkout of the deployed Pages job SHA record SHA, status and JSON from `python3 -IB scripts/smoke-public.py --scripts-only`. Without Docker or releases this compares anonymous HTTPS GET bytes to local output. Require both direct URLs, HTTP 200, `matched: true` and both SHA-256 values. Investigate deployment differences first. This cannot authenticate later pipe responses.

### Anonymous installation and update

The public scripts passed `python3 -IB scripts/smoke-public.py --expect-stable 0.4.4 --version 0.4.3` in a disposable Linux amd64 sandbox with a separate, initially empty Docker daemon, fresh user directories and no registry or GitHub login. The install selected [0.4.4](https://github.com/rocker-code/m2t/releases/tag/v0.4.4), a verified pin selected [0.4.3](https://github.com/rocker-code/m2t/releases/tag/v0.4.3), and two successive updates selected 0.4.4. All four actions verified the version, revision, package, CLI help and expected links in both skill directories. All eight anonymous runner and search image pulls passed digest checks. Fresh agent discovery remains unverified.

After authorization and availability use a disposable Linux amd64 VM with fresh local Docker daemon, system Compose and prerequisites above. Exclude consumer checkouts, fixtures, credentials, user settings and helpers. Without GitHub/GHCR login or tokens independently verify Latest, approval, tag and expected commit. Choose another approved release with both required assets and images. Replace example versions on the deployed revision:

```sh
python3 -IB scripts/smoke-public.py --expect-stable 1.2.1 --version 1.2.0 > anonymous-proof.json
```

Require empty `docker image ls -a -q` without cleaning the daemon. Smoke uses temporary HOME, XDG and Docker config and restricted PATH. It verifies both scripts and outside the checkout runs install pipe, verified pinned download and update pipe twice. Check fresh completion, CLI help and the expected skills before the separate anonymous runner and Minimum pulls (`acquisition`, `runner_pull_status`, `search_pull_status`). Pre-catalog installers acquire the pair themselves. Both updates must restore the original stable package, images and active directory. If stable changes, retry on a fresh VM.

Require exit zero, both comparisons and four actions with `stage: verified`. Record deployed SHA, commands, direct and canonical API URLs by ID, status, fresh confirmations, expected and actual versions, revision, SHA-256, active target, digests, inspections, help and skill links (four for new packages, two for single-skill pins). Compare to reviewed metadata. On failure record action, stage, available status and next step without raw responses, signed URLs, credentials or private logs. Check network, publication and daemon before retrying on another VM. Smoke removes temporary HOME on exit.

### Fresh session discovery (pending)

Repeat manually in another disposable VM with fresh user, HOME, XDG and Docker settings. Keep directories, PATH and user constant. Outside checkouts without local skills, after the install pipe start separate fresh OpenCode and Codex sessions. Record global skill path and public `m2t --help` result for each. In new sessions try English, Portuguese and Spanish installation prompts. Expect current version reporting without install, update or project writes.

Select the other version by verified download, update via pipe, then repeat discovery and usage in new sessions for both agents. Update again and verify identity before discarding the VM. Record each agent version, active version and revision, discovered path, command, status, language, prompt outcome or blocker per stage.

After both fresh installation and upgrade to a two-skill release, check discovery of both names. In separate fresh sessions use the website setup sentence on a disposable Magento fixture. Verify the loaded skill, authorization, selected public commands, files and redacted report. Keep any unverified agent or stage pending.

Local simulations use `sh`/`dash`, mock API and Docker and isolated HOME/XDG. Record authenticated candidate, anonymous channel and fresh discovery proofs separately. For both OpenCode and Codex, discovery after installation and after update remains pending. Link and installed text checks establish file delivery only.
