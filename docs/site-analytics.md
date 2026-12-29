# Analytics on m2t.run

Only the GitHub Pages render step reads the public repository Actions variable
`GA_MEASUREMENT_ID`. Set it to `G-H1EC26H34Z` for **M2T – m2t.run**. The renderer
deliberately rejects other streams, including the blog. A stream migration needs a
reviewed change to the allowlist and tests. Never enter a token or API secret.

The regular local render omits the controls and script reference. The Pages build
also omits them if the variable is unset or invalid. The browser requires the
exact production origin, a non-redirecting page and a saved affirmative choice.
No CLI commands, shell scripts or sandbox actions report usage.

## Consent and measurement

The translated prompt appears below the header. Use the footer preference
button to reconsider. The site stores yes/no in `m2t.analytics` on this origin,
separately from language. If storage is unavailable, collection stays off.
Withdrawal stops measurement and removes the stream cookies on the current
browser. It does not delete historical reports.

Configure the Web stream with page loads and enhanced scroll enabled.
Disable history-based page changes, outbound clicks, site search, file downloads,
video and form events. Keep Google Signals and advertising features off. Use one
Google tag directly, with no second container or separate page view call.

| Event | Producer and meaning |
| --- | --- |
| page_view | One Google tag configuration per eligible document. Location contains origin and path, HTTPS referrer is reduced to its origin. |
| scroll | Enhanced measurement at 90% depth, once per page. |
| copy_install_prompt | Clipboard API success for the installation prompt. This does not establish that M2T was installed. |
| click_github | Activation of the repository root link. |
| click_documentation | Wiki or repository docs link, including CI and configuration. |
| change_language | Explicit switch to a different locale. |

Register event-scoped custom dimensions for `site_locale` and `target_locale`
in GA4 Admin → Custom definitions for reporting. Custom events carry the
source locale. Only language changes include the destination, for example
`{"site_locale":"en","target_locale":"pt-BR"}`. No clipboard text or URLs are
passed as custom parameters. Blockers may prevent delivery.

## Verification and rollback

Run `python3 -B -m unittest discover -s tests/site -p '*_test.py'`.
Browser checks require Python Playwright and a working `chromium` on PATH.
They intercept all traffic, abort external requests and inspect the tag queue.
They cannot verify Google processing.

After merge, check the Pages deployment for the main commit. In a fresh browser
inspect Network before a choice and after rejecting. Expect no Google tag or
collection requests. Enable via the footer, verify the stream ID and sanitized
location/referrer in requests, and check Realtime or DebugView in the M2T
property. Scroll past 90% twice, copy the install prompt, follow the repo and
guide links, then change languages. Verify counts, including one page view per
eligible document. Revoke and check cookies and network again.

To disable the integration remove the variable and let the next hourly Pages
build deploy, or rerun the Pages workflow on main. Verify a fresh production
page no longer references analytics.js. Already open tabs need a refresh.
