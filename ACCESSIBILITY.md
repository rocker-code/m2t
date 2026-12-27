# Accessibility in M2T

We want people to be able to read the documentation, navigate [m2t.run](https://m2t.run/) and use the CLI with their preferred input and assistive tools. A useful report describes the task that became difficult, even if you do not know the technical cause.

## Report a barrier

Use the [bug form](https://github.com/rocker-code/m2t/issues/new?template=bug_report.yml) or start a [discussion](https://github.com/rocker-code/m2t/discussions) if the form itself is a barrier.

Include the page and language or the CLI command, the step where you got stuck and the result you expected. If useful, mention the browser, terminal, keyboard navigation, zoom level or assistive technology involved. Screenshots, recordings and personal medical information are unnecessary. Use the [private reporting channel](SECURITY.md) for security issues.

## Reviewing a change

For site changes, check keyboard navigation, visible focus, meaningful control names and readability at increased zoom. For CLI changes, make sure status and errors remain understandable without color. Describe the environments actually tested in the PR. These checks do not constitute a formal accessibility certification.
