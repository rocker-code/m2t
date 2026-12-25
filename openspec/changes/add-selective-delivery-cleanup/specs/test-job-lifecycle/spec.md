# Spec Delta

## ADDED Requirements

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
