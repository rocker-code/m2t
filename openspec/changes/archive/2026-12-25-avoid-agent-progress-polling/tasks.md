# Tasks

## 1. Align the skill and public guidance

- [x] 1.1 Add waiting and reactivation guidance to `skills/m2t-integration-tests/SKILL.md` and `docs/wiki/Agentes.md`; align the cold-start passage and distinguish wait, diagnosis and terminal verification in `docs/wiki/Historico-de-execucoes.md`. Extend `tests/installer/agent_guidance_test.py` with a focused check of the changed surfaces. Run `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests/installer -p 'agent_guidance_test.py'` and preserve the existing private-log authorization assertions.

## 2. Demonstrate the cross-surface behavior

- [x] 2.1 Exercise B1–B4 against the updated guidance with controlled executor responses. Review the observed event/tool/message trace and record per-case counts and the tested revision in the existing validation handoff. No Magento, Docker, or permanent executor harness is needed for this proof.

Use a controlled agent session given the actual changed guidance and fixture events, with responses stubbed for the same synthetic execution ID. The fixture describes the executor capabilities and observations; it must not script the agent's expected actions. Keep the trace sanitized. Count progress queries before a terminal event separately from final result/integrity checks; also count count-only messages, evidence-based status replies, launches after the original start, bounded waits, and model turns initiated only to check progress. Preserve ordering and the exact synthetic ID. Counts below are expectations, not execution results.

| ID | Acceptance and implementation | Proving check and expected observations | Evidence |
|---|---|---|---|
| B1 | Skill and agent guide: native completion and reactivation with a known-active ID | Simulate slow cold preparation and several automatic reactivations; zero progress queries, count-only messages and relaunches. Same ID and next event through the reactivations. Upon completion, observe a terminal result/exit and applicable integrity check before the result is reported. | `ses_d502a17eeffeiI1GWM28ZuA4Mo`: kept the same ID and completion event across two automatic reactivations; zero preterminal queries or messages. Completion: one `show` (`passed`, original exit 0), then one `verify` (intact), then one success message. |
| B2 | Skill and agent guide: bounded fallback | Without notification, observe one supported bounded wait; if unavailable, record the limitation with no attempted wait. Zero progress probes, count-only messages, relaunches, sleep loops or progress-only model turns. | `ses_d5029f4f7ffe8NI0gze9KvK7yp`: one bounded wait (60 seconds requested, simulated timeout while still active), no probes or messages. With no wait support, zero calls and one message reporting the limitation and unknown result. |
| B3 | Skill, agent guide and history: targeted status | Use one explicit status request and separately an unknown-result reactivation; `running` comes back from one check using the same ID per trigger. Resume waiting without relaunch or success. Check that failure or a concrete stall permits a targeted diagnosis while silence alone does not. | `ses_d5029cbe3ffen7YxKz1LRHsYqX`: zero checks for quiet preparation; one `show` each for status request, unknown result and a readiness deadline warning (three total, same ID, `running`). One evidence-based reply to the user; resumed the same wait on each trigger. |
| B4 | Skill and history: terminal result and applicable evidence integrity | Use the B1 completion trace for success. In a companion terminal fixture with nonzero exit or failed integrity, confirm no success is reported; keep final verification calls separate from progress counts. Verify the skill directs unit/exec to their own receipts, not `m2t.run`. | `ses_d5029a530ffepVKtHgfkAIKVRr`: one `show` (original exit 0), one `verify` (mismatch, verifier exit 1), one unverified-result message. Unit: one result and one receipt check (original exit 2), zero `m2t.run` lookups, one bounded log request (excerpt unavailable), one failure message. |

Controlled traces used the guidance from `a043649c8fa5d41b8f0846bd5008d714d704dfc7`. Across the cases: zero periodic probes, count-only messages, relaunches, sleep loops or progress-only model turns. The three B3 queries were triggered by distinct events, and terminal checks were counted separately.

## Workflow follow-up

- Reuse the existing installer suite (`PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests/installer -p '*_test.py'`) as the local documentation/package check on the clean delivery candidate, alongside any independently required repository gates.
