# Engineering Principles

These principles guide design, implementation, review and maintenance. Keep their IDs stable. Record changes through a reviewed pull request with motivation, affected contracts and verification.

## Resolving trade-offs

Protect data, permissions, isolation, the original checkout and the integrity of evidence first. Within those boundaries minimize time to a verified result, resource use and agent context. Preserve reproducibility, recovery, simplicity and product scope throughout. Document unresolved conflicts and choose a compliant alternative before delivery. A faster result with weaker validation fails the acceptance criteria.

## P01 — Performance First

Minimize elapsed time from invocation to verified result. Start only required services, reuse valid state and prefer incremental work. Measure cold and warm paths against equivalent workloads. Explain regressions, alternatives and mitigation in the review. Preserve P02 and P03.

## P02 — Isolation by Default

Separate mutable state by owner, worktree, suite and concurrent job where applicable. Share infrastructure only with explicit ownership and isolation checks. Run two selections concurrently, reset one and verify the other retains its data, generated files and results.

## P03 — Evidence Before Success

A successful test verdict requires an executable selection, valid evidence, a successful process and confirmed completion. Distinguish empty, skipped, incomplete, partial, cancelled, infrastructure and assertion outcomes. Test conflicting process and report signals. Never infer full coverage from a partial selection.

## P04 — Agent First

Make essential operations discoverable, deterministic and usable without interactive input under explicit permissions. Provide stable exit semantics, versioned structured responses and actionable next steps. Test automation without a TTY, including refusals and interruptions.

## P05 — Context Efficiency

Return the smallest useful diagnosis first. Bound and deduplicate output, indicate truncation and expose details by run ID on demand. Compare output bytes and token counts for success, repeated failures and large reports. Preserve the original private evidence.

## P06 — Non-Invasive

Preserve project files, configuration, Git state and existing development services. Require explicit scope for writes and destructive actions. Verify a clean and a modified checkout before and after execution, including failure paths.

## P07 — Reproducibility

Record relevant code, dependency, configuration, image and selection identities without disclosing secrets. Explain differences between runs, identify missing inputs and test that meaningful input changes invalidate reuse.

## P08 — Resource Efficiency

Measure CPU, memory, storage and contention per workload and additional agent. Bound concurrency, start services on demand and reclaim only idle resources with proven ownership. Test at capacity and under constrained resources.

## P09 — Recoverability

Make repeated operations safe. Record incomplete work and provide a bounded recovery path. Interrupt preparation, execution and cleanup, then retry and check for duplicate results, lost evidence or leaked resources.

## P10 — Security and Privacy by Default

Use least privilege. Keep credentials, sensitive data and raw private output out of agent summaries and public artifacts. Make telemetry transparent and opt-in. Refuse deletion when ownership is uncertain. Verify redaction with synthetic secrets and test permission boundaries.

## P11 — Simplicity

Prefer safe defaults and automatic discovery with clear overrides. Justify each required setting. Test the shortest supported first-run workflow and make ambiguous choices explicit before writing.

## P12 — Focus

Tie every feature to validation of Magento changes. Explain which user task improves and how to measure it. Review scope expansion and ongoing maintenance costs before introducing new services or dependencies.
