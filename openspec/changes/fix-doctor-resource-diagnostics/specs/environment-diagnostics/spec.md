# Spec Delta

## MODIFIED Requirements

### Requirement: Conservative managed-resource report
Doctor SHALL distinguish active or busy M2T resources, observed stopped resources, reusable caches, attached disposable resources, possible leftovers and incomplete evidence. Global and selected-worktree results SHALL be evaluated separately. Doctor SHALL NOT infer idleness, ownership from a naming prefix alone, or cleanup eligibility from its observations.

#### Scenario: Active instance and reusable cache
- **WHEN** M2T-labeled instances are running or have a confirmed held lock and a vendor cache exists
- **THEN** doctor reports the instance as active or busy and the cache as reusable or indeterminate, not as disposable debris

#### Scenario: Stopped instance and a free lock
- **WHEN** an instance has consistent ownership metadata, observed stopped containers, no observed active containers and a free lock
- **THEN** doctor reports the stopped observation and free-lock result rather than an unspecified lock failure
- **AND** it keeps unverified instance liveness `UNKNOWN` and does not claim the instance is idle or authorize cleanup

#### Scenario: Terminated jobs and transitional resources
- **WHEN** valid inventory shows exited unit or vendor-build containers, or containers in a potentially active or transitional state
- **THEN** doctor reports observed exited jobs as stopped residuals, not as active or unobservable merely because they exited
- **AND** potentially active or transitional cases are not classified as stopped residuals or evidence of idleness; if liveness cannot be assessed, the applicable result remains `UNKNOWN`

#### Scenario: Potentially orphaned exec volume
- **WHEN** an M2T-labeled disposable exec volume has no associated container but available evidence cannot rule out an in-progress invocation or prove its lifecycle
- **THEN** doctor reports a possible leftover with a safe inspection recommendation and does not call it a proven orphan or remove it

#### Scenario: Instance volume or network remains without observed containers
- **WHEN** the inventory has a valid instance volume or network but no observed container for that instance
- **THEN** doctor identifies the residual category without assuming the instance is idle
- **AND** if lock/liveness evidence is insufficient, doctor reports `UNKNOWN` with a specific reason and inspection action

#### Scenario: Missing or inconsistent ownership evidence
- **WHEN** ownership depends on an unlabeled similarly named resource, or a required inventory probe, lock or metadata check is failed, malformed, missing or contradictory
- **THEN** doctor makes no safe-to-delete claim, preserves the resource and distinguishes unknown from an observed empty inventory
- **AND** each blocking category identifies its affected resource or failed probe with a safe reference and read-only action; a lock probe error is not reported as contention

#### Scenario: Global and selected findings have different scopes
- **WHEN** a Magento worktree is selected and a globally uncertain finding is reliably attributed only to another worktree
- **THEN** global `resources` remains `UNKNOWN` and `selected-resources` does not inherit or attribute that finding to the selection
- **AND** when incomplete inventory, missing ownership or conflicting evidence prevents ruling out an impact on the selected worktree, `selected-resources` is `UNKNOWN` and explains the attribution limitation

### Requirement: Actionable human report and statuses
Doctor SHALL display readable per-check statuses, explanations or safe next actions, and a summary. It SHALL return 0 only when applicable essential checks are healthy, and nonzero for essential failure or inconclusive assessment, with documented exit status meanings. It SHALL NOT expose arbitrary Docker output, raw resource identifiers, credentials or private logs on either stream.

#### Scenario: Untrusted image and resource identifiers
- **WHEN** an image reference, Docker label/name, selected path, configured credential path or probe error contains a secret sentinel or control characters
- **THEN** both output streams contain only fixed status/action text, approved source categories, aggregate counts and report-local references generated independently of raw identifier contents
- **AND** they do not expose the injected value, a reversible representation of it or raw probe output

#### Scenario: Healthy installation
- **WHEN** every applicable essential check succeeds and optional resource observations show no blocking problem
- **THEN** doctor returns 0 with a clear summary and no proposed destructive action, inside a valid worktree or outside one

#### Scenario: Failed or inconclusive assessment
- **WHEN** an essential prerequisite fails or cannot be checked reliably
- **THEN** doctor returns a documented nonzero status, names the affected check and a safe next action, while continuing independent checks where possible

#### Scenario: Selected observation is healthy while global evidence is incomplete
- **WHEN** global `resources` is `UNKNOWN` but all its uncertainties are reliably excluded from the selected worktree and the selected evidence is conclusive
- **THEN** doctor reports `OK` for `selected-resources` without a cleanup assurance, but still reports summary `FAIL` and exits 78 for the essential global failure
- **AND** without a selected worktree, doctor reports the same global outcome and does not produce a selected-worktree resource conclusion
