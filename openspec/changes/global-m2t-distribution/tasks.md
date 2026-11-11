# Tasks

## 1. Bootstraps
- [x] 1.1 Implement complete POSIX-sh install/update entry points, private authenticated download and Git blob verification; prove both under sh/dash and failed/truncated downloads.
- [x] 1.2 Document real curl commands, authentication and pipeline exit semantics in a focused installation guide; check URLs and quoting.

## 2. Installer and CLI
- [x] 2.1 Implement verified allowlisted payload download, preflight and locked immutable HOME/XDG installation; test conflicts, rollback, repeated/concurrent updates and installed --help.
- [x] 2.2 Pull and verify matching runner on both entry points, store immutable digest, and teach installed CLI to use it while preserving overrides/development behavior; prove existing-image update and mismatch cases.
- [x] 2.3 Register own skill globally for OpenCode/Codex without altering projects or third-party files; test destinations and report new-session/PATH instructions accurately.

## 3. Integration verification
- [x] 3.1 Wire dependency-free installer tests and shell syntax/lint checks into existing CI, preserving existing Bats/smoke gates; run available local checks and document unavailable real Docker/agent evidence.
- [ ] 3.2 Review requirement-to-code-to-test evidence and validate exact final change strictly; record any required pending evidence honestly.

## Workflow follow-up
- Independent proposal review and fresh Apply session are required by repository policy.
- Archive only after required implementation and validation gates pass; otherwise retain active change with pending tasks.
- Open a reviewed PR; do not claim install.sh on main exists until merged and image published.
