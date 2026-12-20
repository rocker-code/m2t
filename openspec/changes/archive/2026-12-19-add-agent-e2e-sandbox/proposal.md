# Proposal

## Why

An AI agent running an external client needs a Magento API that survives CLI exit and retains scenario data across requests. The existing `graphql` command deliberately keeps HTTP private and cleans up after PHPUnit, so it cannot provide that endpoint for Rancho or other Magento projects ([#70](https://github.com/rocker-code/m2t/issues/70)).

## What Changes

- Add noninteractive `m2t e2e up|status|seed|reset|down` with an explicit sandbox ID, bounded results, actionable JSON and private diagnostics. Validate GraphQL through the host URL within a preparation deadline.
- Accept a versioned project adapter for test installation, configuration and named scenarios without PHPUnit. Demonstrate two independent projects using the same CLI.
- Isolate the backend per worktree and ID. Publish only HTTP on host loopback, keep application traffic internal, preserve compatible state and restore the installed baseline on explicit reset.
- Protect a running endpoint across sessions and generic cleanup. Preserve integration and private GraphQL behavior.
- Teach agents to select, resume and retire the sandbox and pass its URL to an independent client locally and in CI, including failure cleanup.

## Capabilities

### New Capabilities

- `e2e-sandbox`: Project adapters, observable lifecycle, loopback readiness, persistent scenarios and recovery.

### Modified Capabilities

- `test-job-lifecycle`: Recognize a serving E2E environment as active after CLI exit and protect it during worktree cleanup.
- `agent-test-guidance`: Guide the agent through the public E2E interface and consumer handoff across sessions.

## Impact

Touches the distributed CLI and skill, V2 ownership, dependencies, service topology, runner preparation and restoration, package tests, documentation and live HTTP proofs. Real verification needs isolated, authorized Magento inputs and the matching candidate images. Maestro execution, device forwarding, app builds, Rancho business fixtures, payment simulation and changes to consumer repositories are outside this change.
