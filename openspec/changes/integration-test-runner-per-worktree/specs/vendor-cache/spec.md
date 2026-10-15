# Spec Delta

## Purpose

Provide every worktree with a Composer `vendor/` directory built inside the runner environment and shared between worktrees with identical dependencies, so that a test run needs no PHP or Composer on the host.

## ADDED Requirements

### Requirement: Vendor Cache Key
Each vendor cache entry SHALL be identified by a key derived from the contents of the worktree's `src/composer.json`, its `src/composer.lock` and the runner image identity. A change to any of the three MUST yield a different key.

#### Scenario: Same dependencies share an entry
- **WHEN** two worktrees have byte-identical `src/composer.json` and `src/composer.lock` and use the same runner image
- **THEN** both runs use the same vendor cache entry

#### Scenario: Lock changes
- **WHEN** a worktree's `src/composer.lock` changes
- **THEN** its next run uses a different vendor cache entry from the one it used before

### Requirement: Missing Entry Is Built Automatically
When a run needs a key with no complete entry, the CLI SHALL build it before starting tests, running `composer install` in the runner environment on a copy of the worktree's Composer files. Only the resulting `vendor/` SHALL be kept, and the build MUST NOT write to the worktree.

#### Scenario: First run with a new lock
- **WHEN** an agent runs `m2t test` in a worktree whose key has no entry
- **THEN** the CLI reports that it is building the vendor cache, builds it, and then runs the tests

### Requirement: Builds Are Atomic And Serialized
Only one build SHALL run per key at a time. A run needing a key that is being built SHALL wait for that build. A failed or interrupted build MUST NOT leave an entry that later runs treat as complete.

#### Scenario: Two worktrees need the same new key
- **WHEN** two runs that need the same missing key start at the same time
- **THEN** exactly one build runs, and both runs use its result

#### Scenario: Build fails
- **WHEN** `composer install` fails during a build
- **THEN** the run exits with the vendor-build CLI error code and Composer's output, and the next run for that key starts a new build

### Requirement: Repository Credentials Are Confined To The Build
Composer repository credentials SHALL come from the host's `COMPOSER_AUTH` environment variable or from an auth file path the caller configures. The CLI SHALL make them available only to the build. They MUST NOT be stored in any image, vendor cache entry, instance or log output.

#### Scenario: Build with credentials
- **WHEN** `COMPOSER_AUTH` holds `repo.magento.com` credentials and a build runs
- **THEN** the build downloads the packages, and neither the resulting entry nor any instance contains the credentials

#### Scenario: Missing credentials
- **WHEN** a build is needed and no credentials are configured
- **THEN** the run exits with the vendor-build CLI error code and a message explaining how to provide credentials

### Requirement: Entry Is Mounted Read-Only
An instance SHALL see its vendor cache entry at `src/vendor` as read-only, so that no test run can change dependencies another worktree uses.

#### Scenario: Attempted write to vendor
- **WHEN** any process in a run tries to write under `src/vendor`
- **THEN** the write fails and the cache entry is unchanged

### Requirement: Unused Entries Are Pruned
`m2t gc` SHALL remove vendor cache entries that no existing instance uses and that no build or run holds, and SHALL report the space it freed.

#### Scenario: Entry left behind by a removed worktree
- **WHEN** the only instance using an entry has been removed and `m2t gc` runs
- **THEN** that entry is removed and reported
