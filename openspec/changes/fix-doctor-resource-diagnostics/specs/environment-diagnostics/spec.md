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
- **WHEN** a Magento worktree is selected and an uncertain instance or unit finding, including a volume-only instance, is reliably attributed only to a different existing canonical worktree
- **THEN** global `resources` remains `UNKNOWN` and `selected-resources` does not inherit or attribute that finding to the selection
- **AND** when the foreign origin cannot be established from consistent worktree metadata and complete relevant inventory, `selected-resources` is `UNKNOWN` and explains the attribution limitation

#### Scenario: Dedicated shared-cache listing fails
- **WHEN** a dedicated vendor, exec-vendor or Composer shared-cache listing fails and an independent, trustworthy `label=m2t.instance` volume listing and all other selected probes provide conclusive selected evidence
- **THEN** global `resources` is `UNKNOWN` and identifies the failed shared-cache probe, while `selected-resources` remains `OK`; the broad instance-volume listing still covers dual-labeled volumes and validates their worktree ownership
- **AND** if the broad listing fails or is untrustworthy, `selected-resources` is `UNKNOWN`; in either case summary is `FAIL` and exit is 78

#### Scenario: Resource uncertainty cannot be isolated
- **WHEN** a worktree-bearing instance or unit listing fails, a vendor-build result is inconclusive, or an exec volume's container association is failed or malformed
- **THEN** both global `resources` and, if a worktree was selected, `selected-resources` are `UNKNOWN`
- **AND** doctor identifies the failed or inconclusive check and explains why the selected worktree cannot be excluded

### Requirement: Actionable human report and statuses
Doctor SHALL display readable per-check statuses, explanations or safe next actions, and a summary. It SHALL return 0 only when applicable essential checks are healthy, and nonzero for essential failure or inconclusive assessment, with documented exit status meanings. It SHALL NOT expose arbitrary Docker output, raw resource identifiers, credentials or private logs on either stream.

#### Scenario: Untrusted image and resource identifiers
- **WHEN** an image reference, Docker label/name, selected path, configured credential path or probe error contains a secret sentinel or control characters
- **THEN** both output streams contain only fixed status/action text, approved source categories, aggregate counts and report-local ordinal references; validated private identifiers may determine ordinal order internally
- **AND** neither stream contains an identifier, an injected value, a reversible representation of either, or raw probe output

#### Scenario: Correlate several redacted findings
- **WHEN** multiple resources produce findings in a complete inventory with valid, distinct row identities
- **THEN** doctor uses a fixed source category and distinct ordinal per row, stable for the same inventory regardless of returned row order; group findings use a documented representative row
- **AND** the operator can correlate the reference with the same read-only inventory locally without doctor printing identifiers
- **AND** if the listing fails or identities or record framing cannot be trusted, doctor names the probe without a resource ordinal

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
