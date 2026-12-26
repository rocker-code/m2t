# Design

## Context

The skill starts with the #55 private-log policy, while its integration cold-start passage mentions `runs show` and `runs verify` without saying when to use them. `docs/wiki/Agentes.md` addresses log access; `docs/wiki/Historico-de-execucoes.md` explains the evidence from #12. Neither native completion nor a status snapshot alone establishes a passing test.

## Goals / Non-Goals

**Goals:** Give agents one default for a healthy wait, a fallback when notification is unavailable, and clear triggers for observation or final verification.

**Non-Goals:** Add a CLI wait command, a timer or monitor, executor-specific scheduling, or changes to log authorization or evidence formats.

## Decisions

1. Put standalone waiting guidance beside the private-log rules in the skill and public agent guide. Point to it from cold-start advice and qualify the existing history examples. This resolves the apparent invitation to query during quiet work without hiding the diagnostic commands.
2. Keep the ID and the next expected event in the agent's existing context. Prefer native completion; if unavailable, use a single supported bounded wait (such as a foreground wait with an executor timeout). If no such wait is available, report the limitation and keep the result unresolved. This avoids adding a monitor or relying on repeated sleeps, process probes, or model invocations.
3. Separate a point-in-time status observation from terminal verification. For integration/GraphQL, use the same announced ID and the existing `runs show` and `runs verify` interfaces as applicable. For unit/exec, use the bounded executor result and private receipt; those IDs are not `m2t.run` records. Report the observed failure or uncertainty if the evidence does not support verified success.

## Risks / Trade-offs

- Quiet startup mistaken for a stall → Treat silence alone as insufficient; document the why and when of diagnostic lookups.
- Native notification or a passing-looking artifact mistaken for success → Confirm terminal status, original exit code and applicable integrity, and retain uncertainty for incomplete evidence.
- A static text check mistaken for agent behavior → Pair the existing guidance checks with controlled traces of an agent following the changed text; do not claim live Magento execution or real executor conformance from a simulation.

## Migration Plan

No migration. Publish the updated skill and documentation through the existing distribution workflow.
