# Spec Delta

## MODIFIED Requirements

### Requirement: Explicit follow of one file
Only `-f` or `--follow` SHALL continue after the initial excerpt, forwarding newly appended bytes from the same file until interrupted or a read failure occurs. The reader SHALL remain independent of producer completion, signals and cleanup.

#### Scenario: New writes and interruption
- **WHEN** an operator starts follow on an empty or populated log and another execution starts
- **THEN** the reader emits the requested initial lines and subsequent writes exactly once, with only new bytes for `--tail 0`, and never switches executions
- **AND** Ctrl+C exits the reader with status 130 while a live producer can continue writing undisturbed

#### Scenario: Interruption immediately after an append
- **WHEN** the reader receives SIGINT while rechecking a valid target immediately after forwarding appended bytes
- **THEN** the reader exits promptly with status 130, without further stdout or stderr output

#### Scenario: Lost target
- **WHEN** the selected file disappears, is replaced, becomes inaccessible or is detectably truncated while following
- **THEN** the reader terminates promptly with a short diagnostic and nonzero status without waiting for recovery or reading a replacement
