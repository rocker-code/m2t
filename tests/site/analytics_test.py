"""Offline GA4 build checks. Optional Chromium tests intercept every request."""
import json
from pathlib import Path
import runpy
import shutil
import unittest
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
SITE = runpy.run_path(str(ROOT / 'scripts/site/render.py'))
STREAM = 'G-H1EC26H34Z'
ORIGIN = 'https://m2t.run'

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


class BuildTest(unittest.TestCase):
    def test_stream_boundary(self):
        for value in (None, '', 'G-0000000000', '"><script>'):
            for _, html in SITE['pages'](measurement_id=value):
                self.assertNotIn('analytics.js', html)
                self.assertNotIn('id="preferences"', html)
                self.assertNotIn('data-install-prompt', html)

    def test_localized_controls(self):
        labels = json.loads((SITE['SOURCE'] / 'analytics/labels.json').read_text())
        self.assertCountEqual(labels, SITE['LOCALES'])
        for lang, strings in labels.items():
            self.assertEqual(strings.keys(), labels['en'].keys())
            self.assertTrue(all(s.strip() for s in strings.values()))
            html = SITE['render'](lang, SITE['catalog'](lang), 'v1.2.3', STREAM)
            self.assertEqual(html.count('data-install-prompt'), 1)
            self.assertEqual(html.count('src="/analytics.js"'), 1)
            self.assertIn(strings['purpose'], html)
            self.assertIn('v1.2.3', html)
            self.assertNotIn('googletagmanager.com', html)


@unittest.skipUnless(sync_playwright and shutil.which('chromium'), 'requires Playwright and Chromium')
class BrowserTest(unittest.TestCase):
    def setUp(self):
        runtime = sync_playwright().start()
        self.addCleanup(runtime.stop)
        browser = runtime.chromium.launch(executable_path=shutil.which('chromium'))
        self.addCleanup(browser.close)
        self.page = browser.new_page(viewport={'width': 360, 'height': 740}, locale='en-US')
        self.page.set_default_timeout(3500)
        self.external = []
        self.errors = []
        self.page.on('pageerror', lambda err: self.errors.append(str(err)))
        self.pages = {str(path.relative_to(SITE['SITE'])): html
                      for path, html in SITE['pages'](measurement_id=STREAM)}
        self.page.route('**/*', self.respond)
        self.page.add_init_script("""
          Object.defineProperty(navigator, 'clipboard', {value: {
            writeText: async text => { if (window.deny) throw Error('denied'); window.copied = text; }
          }});
        """)

    def respond(self, route):
        url = urlsplit(route.request.url)
        if url.hostname not in ('m2t.run', 'preview.example'):
            self.external.append(route.request.url)
            route.abort()
            return
        path = url.path.lstrip('/')
        if url.path.endswith('/'):
            route.fulfill(body=self.pages[path + 'index.html'], content_type='text/html')
        else:
            route.fulfill(path=SITE['SITE'] / path)

    def events(self):
        return self.page.evaluate('() => (window.dataLayer || []).map(args => Array.from(args))')

    def test_preferences(self):
        p = self.page
        p.goto('https://preview.example/')
        self.assertFalse(p.is_visible('#analytics'))
        p.goto(ORIGIN + '/ar/')
        self.assertTrue(p.is_visible('#analytics'))
        self.assertTrue(p.evaluate('document.documentElement.scrollWidth <= innerWidth'))
        p.click('#analytics [value=no]')
        p.goto(ORIGIN + '/pt-br/?private=1#top')
        self.assertFalse(p.is_visible('#analytics'))
        self.assertEqual(self.external, [])
        self.assertEqual(self.events(), [])
        p.click('#preferences')
        with p.expect_request('https://www.googletagmanager.com/**'):
            p.keyboard.press('Enter')
        config = self.events()[1]
        self.assertEqual(config[:2], ['config', STREAM])
        self.assertEqual(config[2]['page_location'], ORIGIN + '/pt-br/')
        p.reload()
        self.assertEqual(len(self.events()), 2)
        p.evaluate("document.cookie = '_ga=example; path=/'")
        p.click('#preferences')
        with p.expect_navigation():
            p.click('#analytics [value=no]')
        self.assertEqual(self.events(), [])
        self.assertNotIn('_ga=', p.evaluate('document.cookie'))
        self.assertEqual(self.errors, [])

    def test_locale_redirect_preserves_fragment_on_site(self):
        p = self.page
        p.add_init_script("localStorage.setItem('m2t.language', 'pt-BR')")
        p.goto(ORIGIN + '/#workflow', wait_until='commit')
        p.wait_for_url(ORIGIN + '/pt-br/#workflow')
        self.assertEqual(self.external, [])
        self.assertEqual(self.events(), [])
        p.locator('#language summary').click()
        p.locator('#language a[lang="es"]').click()
        p.wait_for_url(ORIGIN + '/es/#workflow')
        self.assertEqual(self.external, [])

    def test_actions(self):
        p = self.page
        self.pages['index.html'] = SITE['render']('en', SITE['catalog']('en'), 'v0.4.4', STREAM)
        p.goto(ORIGIN)
        p.click('[data-install-prompt] button')
        p.click('#analytics [value=yes]')
        p.evaluate("""() => {
          for (const button of document.querySelectorAll('#prompt button, #example button')) button.click();
          document.addEventListener('click', e => e.preventDefault(), true);
          for (const path of ['', '/wiki', '/blob/main/docs/wiki/CI.md', '/issues']) {
            document.querySelector('a[href="https://github.com/rocker-code/m2t' + path + '"]').click();
          }
          for (const lang of ['en','pt-BR']) {
            document.querySelector('#language a[lang="' + lang + '"]').dispatchEvent(
              new MouseEvent('click', {bubbles: true, cancelable: true, ctrlKey: true}));
          }
        }""")
        p.evaluate('window.deny = true')
        p.click('[data-install-prompt] button')
        events = self.events()[2:]
        self.assertCountEqual([e[1] for e in events], [
            'copy_install_prompt', 'click_github', 'click_documentation',
            'click_documentation', 'change_language'])
        self.assertEqual(next(e[2] for e in events if e[1] == 'change_language'),
                         {'site_locale': 'en', 'target_locale': 'pt-BR'})
        self.assertEqual(self.errors, [])

    def test_keyboard_copy_and_manual_selection(self):
        p = self.page
        for lang in ('en', 'pt-BR', 'ar'):
            text = SITE['catalog'](lang)
            route = SITE['LOCALES'][lang].route
            self.pages[route.lstrip('/') + 'index.html'] = SITE['render'](lang, text, 'v0.4.4')
            p.goto(ORIGIN + route)
            buttons = p.locator('#prompt button')
            self.assertEqual(buttons.count(), 5)
            for number in range(5):
                buttons.nth(number).press('Enter')
                expected = p.locator('#prompt .message').nth(number).text_content()
                self.assertEqual(p.evaluate('window.copied'), expected)
            self.assertTrue(buttons.last.evaluate('b => b.matches(":focus-visible")'))
            self.assertEqual(p.evaluate('window.copied'), SITE['PROJECT_PROMPT'])
            status = p.locator('#prompt [role=status]').last
            self.assertEqual(status.text_content(), text['project_copied'])
            p.evaluate('window.deny = true')
            buttons.last.press('Space')
            self.assertEqual(status.text_content(), text['project_manual'])
            self.assertEqual(p.evaluate('window.getSelection().toString()'), SITE['PROJECT_PROMPT'])
            self.assertTrue(p.locator('#prompt .message').last.evaluate('m => m.scrollWidth <= m.clientWidth'))
        self.assertEqual(self.errors, [])

    def test_storage_blocked(self):
        p = self.page
        p.add_init_script("Object.defineProperty(window, 'localStorage', {get() {throw Error()}})")
        p.goto(ORIGIN)
        p.click('#analytics [value=yes]')
        p.click('[data-install-prompt] button')
        self.assertEqual(self.external, [])
        self.assertEqual(self.events(), [])
        self.assertEqual(self.errors, [])
