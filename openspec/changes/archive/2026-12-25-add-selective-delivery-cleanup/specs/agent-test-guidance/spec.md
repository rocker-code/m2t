# Spec Delta

## ADDED Requirements

### Requirement: Asynchronous delivery cleanup handoff
The distributed skill SHALL teach agents to collect public IDs from bounded execution summaries, confirm delivery before dispatch and pass a fixed project root and explicit actions to a closeout subagent. The workflow SHALL let the main queue continue independently and retain a bounded per-target result and exit code for review and retry. Scheduling, delivery confirmation and checkout policy belong to the agent workflow.

#### Scenario: Collect and dispatch
- **WHEN** a delivery uses disposable project helpers or requests release of idle integration search memory
- **THEN** the agent records the corresponding `exec-…` IDs and, only for the requested stop, the latest successful standalone integration `run-…` ID
- **AND** no worker acts before confirmation or on an empty selection; the worker uses public `m2t gc selected` preview and explicit confirmation for the authorized targets in the original project

#### Scenario: Main queue advances while the worker runs
- **WHEN** the worker is still processing its selection
- **THEN** the next task can begin without waiting for cleanup, and completion is recorded separately from test and delivery outcomes

#### Scenario: Recover a partial result
- **WHEN** one target fails or is preserved while another succeeds
- **THEN** closeout records each ID, action, status and reason, distinguishes completed targets from unresolved ones and can retry the same selection after checking the reason
- **AND** the agent never substitutes a newer ID, infers targets from logs or Docker, deletes a checkout or escalates to global GC, teardown, pruning or manual Docker changes
