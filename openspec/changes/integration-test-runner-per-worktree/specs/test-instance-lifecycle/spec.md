# Spec Delta

## Purpose

Give every git worktree of a Magento 2 project its own isolated, long-lived integration test instance, so that concurrent agents can run integration tests without affecting each other or the source tree they test.

## ADDED Requirements

### Requirement: Instance Is Derived From The Worktree
The CLI SHALL resolve the target worktree as the nearest ancestor of the current directory, or of an explicit `--worktree` path, that contains `src/composer.json` and `src/dev/tests/integration`. It SHALL derive one stable instance name from that worktree's canonical absolute path. Distinct paths MUST yield distinct names.

#### Scenario: Same worktree resolves to the same instance
- **WHEN** an agent runs the CLI twice from different subdirectories of the same worktree
- **THEN** both invocations target the same instance name

#### Scenario: Different worktrees with the same directory name
- **WHEN** two worktrees `/a/feature` and `/b/feature` each run the CLI
- **THEN** each targets a different instance

#### Scenario: Directory outside any Magento worktree
- **WHEN** the CLI runs from a directory with no ancestor containing `src/composer.json` and `src/dev/tests/integration`
- **THEN** it exits with a CLI error code and a message naming the expected layout, and creates no instance

### Requirement: Instance Is Created On Demand And Reused
The first test run for a worktree SHALL create its instance and wait until every service it depends on is healthy before tests start. Later runs SHALL reuse the running instance instead of recreating it.

#### Scenario: First run creates the instance
- **WHEN** no instance exists for the worktree and the agent runs `m2t test <path>`
- **THEN** the instance is created, its services become healthy, and only then does the test run start

#### Scenario: Later run reuses the instance
- **WHEN** the instance is already running and the agent runs `m2t test <path>` again
- **THEN** the run starts without recreating the instance's services

### Requirement: Instances Share No Mutable State
Each instance SHALL have its own network, database server, search engine, message broker and writable test paths. An instance's test run MUST NOT read or write another instance's database, search indices, queues, sandbox or generated code.

#### Scenario: Concurrent runs in two worktrees
- **WHEN** two agents run the integration suite at the same time in two worktrees on different branches
- **THEN** each run executes its own worktree's code against its own services, and neither run fails because of the other

#### Scenario: Instance publishes no host ports
- **WHEN** any number of instances are running
- **THEN** no instance binds a port on the host, so instances never collide on host ports or with the project's development stack

### Requirement: Worktree Is Never Written
Running, resetting or removing an instance MUST NOT create, modify or delete any file in the worktree, including ignored files, ownership and permissions. The only exception is a report file at a path the caller explicitly requested. A `vendor/` that already exists in the worktree MUST be ignored, not used.

#### Scenario: Worktree is unchanged after a run
- **WHEN** an agent records `git status --porcelain --ignored` and file ownership in a worktree, runs the integration suite, and records them again
- **THEN** both recordings are identical

#### Scenario: Host vendor directory is ignored
- **WHEN** the worktree contains its own `src/vendor`
- **THEN** the run uses the shared vendor cache and leaves the worktree's `src/vendor` untouched

### Requirement: One Run At A Time Per Instance
The CLI SHALL hold an exclusive lock per instance for the length of a run. A second run for the same instance SHALL wait for the lock and say that it is waiting. With `--no-wait` it SHALL instead exit immediately with a distinct CLI error code.

#### Scenario: Second run waits
- **WHEN** a run is in progress in a worktree and a second `m2t test` starts in the same worktree
- **THEN** the second invocation prints that it is waiting, and starts only after the first finishes

#### Scenario: Second run without waiting
- **WHEN** a run is in progress and `m2t test --no-wait` starts in the same worktree
- **THEN** it exits immediately with the "instance busy" CLI error code and does not touch the running instance

#### Scenario: Lock released after a crash
- **WHEN** the process holding the lock is killed
- **THEN** the next run for that instance acquires the lock without manual cleanup

### Requirement: Instance Teardown
`m2t down` SHALL stop and remove the current worktree's instance, together with its network and every per-instance volume. It MUST NOT remove the shared vendor cache or any other instance.

#### Scenario: Down removes only the current instance
- **WHEN** instances exist for worktrees A and B and `m2t down` runs in A
- **THEN** A's containers, network and per-instance volumes are gone, and B and the vendor cache are unaffected

#### Scenario: Down with no instance
- **WHEN** `m2t down` runs in a worktree that has no instance
- **THEN** it exits successfully and reports that there was nothing to remove

### Requirement: Instance Reset
`m2t reset` SHALL discard the current instance's integration database, sandbox, generated code and deployed test modules, and leave the instance ready so the next run starts from a clean installation.

#### Scenario: Reset after a broken sandbox
- **WHEN** a previous run was interrupted during sandbox installation and `m2t reset` runs
- **THEN** the next `m2t test` performs a fresh sandbox installation and does not reuse any artifact from the interrupted run

### Requirement: Orphan Garbage Collection
`m2t gc` SHALL remove every instance whose worktree path no longer exists. With `--idle <duration>` it SHALL also remove instances with no run in that period. It SHALL list what it removed and MUST NOT remove an instance whose lock is held.

#### Scenario: Worktree deleted without teardown
- **WHEN** a worktree directory is removed while its instance still exists, and `m2t gc` runs
- **THEN** that instance and its per-instance volumes are removed and reported

#### Scenario: Busy instance is kept
- **WHEN** `m2t gc --idle 0s` runs while another instance has a run in progress
- **THEN** the busy instance is not removed

### Requirement: Instance Status
`m2t status` SHALL list every instance with its worktree path, state (running, stopped, busy), the time of its last run and its vendor cache key. It SHALL mark instances whose worktree no longer exists.

#### Scenario: Listing instances
- **WHEN** two instances exist and one worktree has been deleted
- **THEN** `m2t status` lists both and marks the one with the missing worktree as orphaned
