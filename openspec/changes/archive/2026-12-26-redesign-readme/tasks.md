# Tasks

## 1. Make setup commands independently copyable

- [x] 1.1 Replace the two root README transfer blocks with the one-line forms in [Getting started](design.md#getting-started). Adapt `tests/installer/bootstrap_test.py` to check one physical line per block, the correct endpoint and completion marker, the pending warning and version guidance. Verify that the three Portuguese guides still match the original multiline command and that both README commands match its reviewed single-line equivalent.
- [x] 1.2 Exercise the exact README lines with the existing isolated `sh` and `dash` fixtures. Verify that a complete response returns the script status, failed transfers retain their error status, and empty, truncated, wrong-marker and non-200 responses never execute the body. Confirm temporary storage is removed on success and failure. Run the bootstrap tests without contacting public endpoints.

## 2. Follow the project page in the root README

- [x] 2.1 Adapt the [preview](design.md#m2t) to the repository root, preserving the two checked blocks. Compare the introduction and ten subsequent topics in order against the reference HTML. Verify that the opening links jump to setup, prompts and configuration and that the checkout example connects the problem to the workflow.
- [x] 2.2 Include the selected logo, hero and isolation artwork as documentation assets. Resolve links from the root and verify that images, guides, license and skill targets will be present in a clean checkout. Check light and dark presentations and image fallback text without relying on the rest of the local design bundle.
- [x] 2.3 Trace the page's setup prompt through authorized initialization, the two generated files, suite checks and one existing unit test. Retain custom suite settings, GraphQL data requirements, separate E2E guidance, PHP access limits and diagnostic links. Run `tests/installer/agent_guidance_test.py` and verify the README covers the setup prompt without weakening existing skill checks.

## 3. Review the complete reader experience

- [x] 3.1 Render the finished README at desktop and phone widths. Follow the setup links, expand examples, and copy each roughly 500-character command separately into a text viewer. Confirm each copy matches the tested line, with scrolling confined to its block and the validation warning visible before both commands.
- [x] 3.2 Run the bootstrap, agent guidance and simulated distribution tests together. Review the scoped diff for unintended changes to the installer, CLI, skill, project page and existing local edits. Record simulated results separately from the pending public channel proof.

## Verification

- **Local and simulated:** All 36 tests passed together (3 bootstrap, 12 agent guidance, 21 simulated distribution). The transfer test covered 56 cases across both command formats and shells. Files outside the change matched the initial working tree.
- **Rendering:** A clean export based on `origin/main` (`7a29970`) with the README and three assets resolved all local targets without the design bundle. In a local GitHub-style Chrome preview at 1280 and 375 px, both themes showed the warning, both examples expanded, and the copied install and update lines matched all 501 and 499 characters respectively.
- **PR branch:** All 43 tests passed on the updated base (3 bootstrap, 16 agent guidance, 24 simulated distribution). The three original images matched the tracked files in `site/` byte for byte. The README uses those paths and retains the site preview and publication instructions. The browser checks passed again with all three examples expanded.
- **Public channel:** Anonymous installation and update remain unverified. No live transfer was attempted.
