# Spec Delta

## MODIFIED Requirements

### Requirement: Preserve test outcomes and access boundaries
The skill SHALL retain the existing selection, bounded summary/error and private operational-log contract for integration, GraphQL and unit tests, hooks, generic exec, durable run evidence and explicit source/Git access. It SHALL distinguish tests that ran and failed from preparation/diagnostic failures without routinely reading successful logs, suppressing available failure evidence or rewriting exit codes. It SHALL NOT instruct a verbose or streaming mode on execution commands.

#### Scenario: PHPUnit fails
- **WHEN** a selected test runs and fails
- **THEN** the agent preserves the original status and requested JUnit, inspects only a relevant limited excerpt as needed, and does not reinterpret the summary as proof of success or demand raw PHPUnit output on the caller stream

#### Scenario: Environment fails before PHPUnit
- **WHEN** m2t reports a prerequisite, service or selection error before tests execute
- **THEN** the agent reports that no test passed, retains the actual status, stage and accessible log path or explicit log-unavailable indication, and uses public diagnostics without treating a partial log as complete evidence

#### Scenario: Successful execution
- **WHEN** `test`, `graphql`, `unit` or `exec` succeeds with a bounded result
- **THEN** the agent does not automatically read the complete operational log, infer missing detail from silence or request a verbose or live-streaming mode

#### Scenario: Distinct evidence stores
- **WHEN** the agent needs run metadata or a failure transcript
- **THEN** it uses `runs show <id> --json` and `runs verify <id>` only for integration/GraphQL, and accesses the indicated private execution log/receipt for unit/exec, without treating the latter as `m2t.run` records or exporting sensitive logs by default

#### Scenario: Tool needs source or Git mutation
- **WHEN** an agent selects a tool requiring access to original files or Git metadata
- **THEN** it explains the default disposable-copy isolation and grants `--write` and/or `--git` only by explicit intent, preserving hooks and worktree-safety rules

## ADDED Requirements

### Requirement: Explicit authorization for continuous reading
The distributed skill, CLI help and public command documentation SHALL prominently distinguish operator follow in another terminal from agent diagnosis. They MUST direct agents to use summaries first and prohibit autonomous follow, including `tail -f`, repeated reads, polling loops and streaming subprocesses. Only an explicit user request for the agent to perform follow authorizes `m2t logs -f` or `--follow`.

#### Scenario: Waiting or implementing
- **WHEN** a run is quiet or a user asks an agent to build the feature or run tests
- **THEN** guidance forbids filling the wait with continuous output or treating feature or test authorization as consent to follow

#### Scenario: Separate examples
- **WHEN** a reader consults help, documentation or the installed skill
- **THEN** operator follow is clearly labelled separately from a bounded agent example such as `m2t logs <id> --tail 30` after failure
- **AND** agents expand excerpts only for a concrete diagnostic need, avoid complete success logs and protect unredacted content from disclosure
