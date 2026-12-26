# Spec Delta

## ADDED Requirements

### Requirement: Agent-operated Git workflow
The distributed skill SHALL teach agents to use `m2t git` for the intended checkout and link to the Git configuration guide. It SHALL distinguish inspection, checkout or index writes, and remote publication, and direct agents to preserve hook failures without altering hooks or accessing credential contents.

#### Scenario: Authorized commit or push without host PHP
- **WHEN** an agent needs to commit or publish on a project with PHP hooks
- **THEN** it selects the intended worktree, uses `m2t git` for the authorized operation, and treats Git success as necessary before claiming it completed
- **AND** on a hook or configuration failure it reports the diagnostic and does not fall back to a hook-bypassing command

#### Scenario: Missing SSH configuration
- **WHEN** an authorized push fails because an SSH input is missing or invalid
- **THEN** the skill directs the agent to the documented `.m2t/config.json` settings and diagnostics without asking it to read or copy a private key
