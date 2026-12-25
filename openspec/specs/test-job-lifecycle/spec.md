# test-job-lifecycle Specification

## Purpose
Makes the same GraphQL sandbox command usable in noninteractive CI with explicit job isolation, host-accessible evidence and safe resource cleanup.

## Requirements

### Requirement: Explicit CI sandbox identity
CI SHALL be able to select a sandbox identity independent of the checkout path. Concurrent jobs or PRs SHALL NOT share mutable functional state, even when they use the same path; an existing identity SHALL be reusable only under exclusive locking and validated state.

#### Scenario: Disposable runner
- **WHEN** a job uses a new explicit sandbox identity without cached volumes or installation
- **THEN** `m2t graphql` prepares and runs the real selected test without interaction using the image selected for that job, whether a locally built candidate before merge or the published image after merge

#### Scenario: Persistent runner with compatible cache
- **WHEN** a later job on a persistent runner selects its own identity and compatible image/vendor cache
- **THEN** it reuses only validated compatible resources, not another job's mutable installation

#### Scenario: Same checkout path in concurrent jobs
- **WHEN** two jobs use the same checkout path but different identities
- **THEN** each has separate mutable resources and neither job's cleanup removes or overwrites the other's state

#### Scenario: Same identity contention
- **WHEN** two commands select the same sandbox identity concurrently
- **THEN** they serialize through the existing lock policy or the second fails as busy when `--no-wait` is requested

### Requirement: Lifecycle operations honor scope and locks
Status, reset, down and garbage collection SHALL honor environment ownership and active locks. Unscoped down SHALL target all M2T environments of the selected worktree; explicit integration/GraphQL scope SHALL limit deletion. Operations SHALL preserve other worktrees/jobs, shared MariaDB and vendor caches by default, and historical evidence. No lifecycle operation SHALL remove Git worktree files, branches or registration.

#### Scenario: Functional reset and teardown
- **WHEN** an operator explicitly selects an idle functional sandbox for reset or down
- **THEN** only that scope/job's mutable resources, owned database and exclusive account are discarded, leaving integration, other jobs and shared dependencies intact

#### Scenario: Concurrent garbage collection
- **WHEN** garbage collection encounters an active sandbox or down encounters an active selected environment
- **THEN** garbage collection preserves it and down fails busy before deleting any selected resource rather than interrupting the execution

#### Scenario: Worktree-wide teardown
- **WHEN** the caller confirms down without a scope for one idle worktree
- **THEN** its M2T tool/unit/integration/GraphQL resources and owned databases are removed while another worktree, the shared server/volume, reusable dependency caches, Git checkout and retained run/batch evidence remain unchanged

### Requirement: Noninteractive job evidence and cleanup
A CI job SHALL be able to collect requested JUnit, phase timings and diagnostic logs on the host before cleaning its own resources after success or failure. Cleanup after controlled cancellation SHALL be supported where the runner executes finalization; abrupt termination SHALL have documented recovery.

#### Scenario: Successful or failed job
- **WHEN** a job succeeds, a test fails or preparation fails
- **THEN** the job retains its applicable exit status, collects available artifacts and diagnostics before removing its exclusive resources without deleting reusable caches

#### Scenario: Controlled cancellation or abrupt loss
- **WHEN** the runner performs a cancellation finalizer
- **THEN** the job's own resources are cleaned after diagnostics where possible
- **WHEN** an abrupt loss prevents finalization
- **THEN** documented status/gc recovery identifies orphaned resources without treating another active job as orphaned

### Requirement: Reproducible CI example
The repository SHALL provide a GitHub Actions example that invokes the same `m2t graphql` interface with a job-specific identity, explicitly selected image, artifacts and cleanup, and distinguishes cold and warm execution evidence. The example SHALL work with a candidate image built from the change's Dockerfile before publication and with a pinned published image after publication.

#### Scenario: CI example followed on supported runner
- **WHEN** an operator follows the documented example on a Docker/Compose-capable runner
- **THEN** it shows preparation, a real GraphQL test, host-accessible JUnit/logs/timings and cleanup on applicable job outcomes without edits to the consumer pipeline

### Requirement: Published-image delivery gate
The GraphQL sandbox SHALL NOT be declared delivered until the image from the merged implementation is published by the repository's existing image workflow and a CI consumer completes a real functional GraphQL test using that published image. The evidence SHALL identify the implementation SHA, immutable image digest, selected application SHA, test count and outcome.

#### Scenario: Pull request verification before publication
- **WHEN** the implementation is still a pull request and the image publication job is inapplicable to pull requests
- **THEN** functional and CI-example checks run with a candidate image built from that exact implementation Dockerfile (or an ephemeral image pinned to its SHA), and the published-image delivery gate remains pending

#### Scenario: Merged image passes consumer test
- **WHEN** the implementation is merged, the existing image workflow publishes its image and a CI consumer selects that image by immutable digest
- **THEN** delivery evidence records the merged implementation SHA, digest, application SHA, positive test count, result and artifact links before calling the GraphQL capability delivered

#### Scenario: Publication or consumer validation fails
- **WHEN** the publication fails or the published-image consumer cannot complete a real GraphQL test
- **THEN** delivery remains blocked and the failure is reported without substituting pre-merge local-image success for published-image proof

### Requirement: Destructive teardown preview and consent
Down SHALL support `--dry-run` to show its exact owned-resource and database selection without mutation. Real deletion SHALL require interactive confirmation or explicit `--yes` for automation. Noninteractive execution without confirmation SHALL fail without deleting. Preview SHALL NOT start services, provision state or expose credentials.

#### Scenario: Agent previews deletion
- **WHEN** the caller runs `m2t --worktree <path> down --dry-run`
- **THEN** M2T lists only the selected worktree's owned targets, reports activity or ownership blockers and changes no runtime state

#### Scenario: No unattended destructive default
- **WHEN** down is invoked without a TTY and without `--yes`
- **THEN** it explains the confirmation requirement and deletes nothing

#### Scenario: Confirmation and changed ownership
- **WHEN** consent was obtained but ownership or target identity changes before deletion
- **THEN** M2T revalidates and refuses the mismatched deletion rather than removing by name or prefix alone

### Requirement: Retryable targeted database removal
Down SHALL verify database/account ownership before removal, retain a deletion record until cleanup succeeds and report partial failure truthfully. If shared MariaDB is unavailable, cleanup SHALL retain enough ownership information to retry later without silently dropping unrelated databases or claiming completion.

#### Scenario: Database server unavailable
- **WHEN** confirmed teardown cannot reach the shared MariaDB service to remove an owned database
- **THEN** it returns nonzero, records pending cleanup without forgetting that database, and a later retry targets only the same owned resources

#### Scenario: Removed environment used again
- **WHEN** a command runs after that environment was successfully removed
- **THEN** M2T recreates only the preparation and databases required by that command without altering the preserved Git worktree

### Requirement: Explicit dependency refresh
`m2t reset --scope vendor` SHALL invalidate prepared dependency associations for the selected worktree under exclusive environment locking without deleting shared revisions used elsewhere. It SHALL leave application phases marked for compatibility checks on next use and SHALL NOT reset databases or upgrade Magento merely to refresh a tool's dependencies.

#### Scenario: Custom install input changed
- **WHEN** the caller explicitly resets vendor after changing an opaque script/plugin input
- **THEN** the next dependency-requiring command rebuilds before use even when manifest and lock bytes are unchanged, without reusing a revision invalidated for that environment

#### Scenario: Another environment uses the same revision
- **WHEN** vendor reset targets one worktree while another is using an associated immutable vendor
- **THEN** the other environment's revision remains intact and only the selected worktree's next preparation is forced

### Requirement: Protect serving E2E selections across commands
Worktree lifecycle operations SHALL treat a serving E2E selection as active after CLI exit. Generic cleanup SHALL preserve active or unverifiable E2E resources. Only confirmed `e2e down` for the exact worktree and ID SHALL be able to retire a serving selection. Existing worktree-wide consent and ownership rules SHALL continue to apply to idle environments.

#### Scenario: Client between requests
- **WHEN** a sandbox still serves HTTP but no CLI command holds its lock and the caller requests garbage collection or unscoped down
- **THEN** GC preserves the selected active environment and unscoped down fails busy before deleting any selected resources
- **AND** the agent can still discover the same endpoint through E2E status

#### Scenario: Scope boundaries
- **WHEN** an integration or functional GraphQL reset or scoped down runs with a neighboring E2E selection, even with the same token
- **THEN** it leaves the E2E listener and data intact, and E2E cleanup likewise preserves the other scopes

### Requirement: Explicit selective garbage collection
`m2t [--worktree <root>] gc selected` SHALL accept one or more `--remove-exec <exec-id>` or `--stop-search <run-id>` options in any combination, exactly one of `--dry-run` and `--yes`, and optional `--json`. It SHALL bind all targets to one canonical project root (current root or explicit selection). It SHALL never expand the list, invoke general GC or alter the contracts of other lifecycle commands.

#### Scenario: Reject the whole malformed request
- **WHEN** arguments include an empty selection, duplicate selector, malformed or wrong-kind ID, raw Docker selector, unknown option, `--idle`, `--runs-older-than`, missing or conflicting consent or repeated mode flag
- **THEN** the CLI exits 64 before discovery or mutation, even if earlier arguments were valid

#### Scenario: Preview a mixed selection
- **WHEN** a caller previews a verified inactive helper and an eligible running service
- **THEN** it sees `would_remove` and `would_stop` for those IDs, in request order
- **AND** no file, lock file, receipt, scratch, helper container or service is created, updated, started, stopped or removed, including on an unprepared root

#### Scenario: Confirmation takes a fresh decision
- **WHEN** a target becomes busy, changes ownership, loses required proof or belongs to another root before `--yes`
- **THEN** M2T preserves it and gives the reason after nonblocking checks under the applicable locks, even after a successful preview
- **AND** only verified selected actions can run; databases, volumes, dependencies, evidence, other jobs, E2E, shared infrastructure and Git state remain intact

### Requirement: Independent and repeatable target results
For valid syntax the CLI SHALL report one result per selector in order, continue independent targets after a failure and never roll back completed actions. `--json` SHALL emit a single object with `mode` (`preview` or `apply`) and `results`, each carrying `id`, `action` (`remove-exec` or `stop-search`), `status` and a stable reason code. Text output SHALL convey the same decisions without exposing private metadata, credentials, command arguments or logs.

#### Scenario: Partial success and safe retry
- **WHEN** one removal fails, a second succeeds and the selected search is already stopped
- **THEN** M2T reports `failed`, `removed` and `already_stopped`, exits 78 and leaves the failed target identifiable
- **AND** retrying those selectors after repair returns `removed`, `absent` and `already_stopped` and exits 0 if eligibility is unchanged

#### Scenario: Preservation and error precedence
- **WHEN** M2T cannot establish inactivity or identity, encounters a busy lock or cannot complete an inspection or action
- **THEN** it reports `preserved` for activity or insufficient authority and `failed` for operational errors; an inspection error never means `absent`
- **AND** exit 78 for any failure or unsafe evidence takes precedence over 73 for busy targets alone; other decisions (`would_remove`, `would_stop`, `removed`, `stopped`, `absent`, `already_stopped`) yield 0 when nothing remains unresolved
