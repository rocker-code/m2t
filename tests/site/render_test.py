"""Check the published files without rewriting them."""
from html import escape
from html.parser import HTMLParser
from pathlib import Path
import runpy
import unittest
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[2]
SITE = runpy.run_path(str(ROOT / 'scripts/site/render.py'))
URLS = {'en': 'https://m2t.run/', 'pt-BR': 'https://m2t.run/pt-br/', 'es': 'https://m2t.run/es/'}


class Page(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.tags = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def find(self, tag, **attrs):
        return [a for name, a in self.tags if name == tag and attrs.items() <= a.items()]


class RenderTest(unittest.TestCase):
    def test_translations_are_complete_before_fallback(self):
        english = SITE['catalog']('en')
        for lang in SITE['LOCALES']:
            with self.subTest(lang=lang):
                texts = SITE['catalog'](lang)
                self.assertEqual(texts.keys(), english.keys())
                self.assertEqual([k for k, v in texts.items() if not v.strip()], [])
                self.assertIn('{name}', texts['heading'])

    def test_missing_and_blank_text_fall_back_to_english(self):
        html = SITE['render']('es', {'menu': '  ', 'unit_prompt': '\n'})
        self.assertIn('aria-label="Toggle navigation"', html)
        self.assertIn('>Use M2T to run the unit tests', html)
        self.assertIn('>What to expect</span>', html)

    def test_text_is_escaped_in_markup_and_attributes(self):
        unsafe = '"><b>&'
        html = SITE['render']('es', {'menu': unsafe, 'unit_prompt': unsafe})
        self.assertIn('aria-label="&quot;&gt;&lt;b&gt;&amp;"', html)
        self.assertIn('class="message">&quot;&gt;&lt;b&gt;&amp;</p>', html)

    def test_checked_in_files_are_current(self):
        for path, content in SITE['pages']():
            with self.subTest(path=path):
                self.assertEqual(path.read_bytes(), content.encode())

    def test_sitemap(self):
        sitemap = ElementTree.parse(ROOT / 'site/sitemap.xml')
        urls = sitemap.findall('.//{http://www.sitemaps.org/schemas/sitemap/0.9}loc')
        self.assertCountEqual([loc.text for loc in urls], URLS.values())

    def test_initial_html(self):
        for lang, url in URLS.items():
            with self.subTest(lang=lang):
                path = ROOT / 'site' / SITE['LOCALES'][lang].lstrip('/') / 'index.html'
                html = path.read_text(encoding='utf-8')
                text = SITE['catalog'](lang)
                page = Page(html)
                self.assertEqual(page.find('html'), [{'lang': lang}])
                self.assertIn(f"<title>{escape(text['title'])}</title>", html)
                self.assertEqual(page.find('meta', name='description')[0]['content'], text['description'])
                for prop, value in [('title', text['title']), ('description', text['description']),
                                    ('url', url), ('image', 'https://m2t.run/hero.png')]:
                    self.assertEqual(page.find('meta', property='og:' + prop)[0]['content'], value)
                self.assertEqual([a['href'] for a in page.find('link', rel='canonical')], [url])
                alternates = page.find('link', rel='alternate')
                self.assertCountEqual(
                    [(a['hreflang'], a['href']) for a in alternates],
                    [*URLS.items(), ('x-default', URLS['en'])],
                )
                ids = [a['id'] for _, a in page.tags if 'id' in a]
                self.assertEqual(len(set(ids)), len(ids))
                for link in page.find('a'):
                    if link['href'].startswith('#'):
                        self.assertIn(link['href'][1:], ids)
                self.assertEqual(len(page.find('p', **{'class': 'message'})), 10)
                for key, value in text.items():
                    if key.endswith(('_prompt', '_outcome', '_detail', '_title')):
                        self.assertIn(escape(value), html, key)
