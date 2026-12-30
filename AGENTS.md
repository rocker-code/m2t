# Agent instructions

This repository develops `m2t`, the CLI for Magento unit, integration and GraphQL tests, E2E backends, PHP tools, Git and hooks, diagnostics and sandbox management. The Magento application under test lives separately. Preserve the existing OpenSpec skills and `skills/m2t-integration-tests/` when changing agent integrations.

Use English by default for project content and new GitHub issues. Preserve localized site content, intentional test inputs and third-party notices.

Agents may be able to access Git-ignored files. Avoid opening or including local credentials, secrets and keys such as `.env`, `auth.json` and private keys in context. Use dummy values in examples. Avoid collecting caches and generated results unnecessarily.

## AI development workflow

For issue-driven work, use the globally installed AI Engineering Workflow as directed by the global OpenCode instructions. Use its skills, protocols, templates and scripts; keep the package outside this repository. Respect project constraints, requested scope and the user's merge choice. Global installation alone neither starts issue work nor authorizes merges, releases or deployments.

## Mandatory engineering principles

**Highest editorial priority — Never mention competitors.** Do not name, link to, quote or indirectly identify competitors in any project record, including issues, milestones, comments, code, commits, pull requests, specifications and Wiki pages. Check every field before writing or publishing. Block and revise any noncompliant draft. Use only M2T requirements and evidence.

Before planning, specifying, implementing or reviewing a change, read and apply the [Engineering Principles](docs/wiki/Engineering-Principles.md). After publication, the [Wiki](https://github.com/rocker-code/m2t/wiki/Engineering-Principles) mirrors the reviewed document. Use the local version for the revision under review.

- Identify applicable principle IDs and affected contracts. Evaluate performance, isolation, evidence, privacy, context, resource cost and recovery in proportion to the change.
- Choose the simplest compliant approach. Explain conflicts and propose a compliant alternative before proceeding with affected work.
- Preserve existing behavior unless the change explicitly revises it. Add relevant regression tests and measure performance-sensitive changes.
- Before completion, report verification, untested assumptions and remaining trade-offs. Record durable architecture decisions when warranted.
- Ground project communications in M2T requirements and evidence. Keep external product comparisons and private research out of all project artifacts.

## Session Progress

For multi-step development tasks:
- Use the native task tracking tool.
- Update progress after each completed task.
- Report meaningful milestones and blockers.
- Keep progress updates concise.
- Never invent completion percentages or ETAs.
- Continue execution without waiting for confirmation.
