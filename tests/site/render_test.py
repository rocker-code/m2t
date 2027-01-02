"""Check the published files without rewriting them."""
from html import escape
from html.parser import HTMLParser
from pathlib import Path
import re
import runpy
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[2]
SITE = runpy.run_path(str(ROOT / 'scripts/site/render.py'))
import matrix_report as report
import results
NAMES = {
    'en': 'English', 'pt-BR': 'Português (Brasil)', 'es': 'Español', 'de': 'Deutsch',
    'fr': 'Français', 'it': 'Italiano', 'nl': 'Nederlands', 'pl': 'Polski',
    'uk': 'Українська', 'he': 'עברית', 'ja': '日本語', 'ko': '한국어',
    'zh-Hans': '简体中文', 'ar': 'العربية', 'ru': 'Русский', 'hi': 'हिन्दी',
}
ROUTES = {lang: '/' if lang == 'en' else f'/{lang.lower()}/' for lang in NAMES}
URLS = {lang: 'https://m2t.run' + route for lang, route in ROUTES.items()}


def direction(lang):
    return 'rtl' if lang in ('ar', 'he') else 'ltr'


def without_isolates(html):
    return html.replace('<bdi dir="ltr">', '').replace('</bdi>', '')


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
    def test_project_prompt_matches_guides_and_follows_installation(self):
        sentence = 'Use the m2t-setup skill to configure m2t for this project.'
        for name in ('README.md', 'docs/installation-global.md', 'docs/wiki/Installation.md', 'docs/wiki/Agents.md'):
            guide = (ROOT / name).read_text()
            self.assertEqual(guide.count(sentence), 1)
            self.assertIn('0.4.4', guide)
        for lang in NAMES:
            with self.subTest(lang=lang):
                text = SITE['catalog'](lang)
                for tag in (None, 'v0.4.3', 'v0.4.4-rc.1'):
                    html = SITE['render'](lang, text, tag)
                    self.assertNotIn('m2t-setup', html)
                    self.assertNotIn(escape(text['project_label']), html)
                html = SITE['render'](lang, text, 'v0.4.4', 'G-H1EC26H34Z')
                self.assertEqual(html.count(sentence), 1)
                start = html.split('<div id="prompt">')[1].split('</section>')[0]
                installation, panel = start.rsplit('<div class="panel"', 1)
                self.assertEqual(installation.count('class="message"'), 4)
                self.assertEqual(installation.count('data-install-prompt'), 1)
                self.assertNotIn('data-install-prompt', panel)
                self.assertLess(html.index(sentence), html.index('<section id="configuration"'))
                self.assertIn(f'<p class="message" lang="en" dir="ltr">{sentence}</p>', panel)
                self.assertIn(escape(text['project_label']), panel)
                self.assertIn(escape(text['project_help']), panel)
                self.assertIn('Magento', text['project_help'])
                page = Page('<div class="panel"' + panel)
                button, = page.find('button')
                self.assertIn('hidden', button)
                self.assertEqual(button['aria-label'], text['copy'] + ': ' + text['project_label'])
                self.assertEqual(len(page.find('p', role='status')), 1)
                for key in ('copied', 'manual'):
                    self.assertEqual(page.tags[0][1]['data-' + key], text['project_' + key])

    def test_localized_matrix_and_readme_agree(self):
        for count in (3, 4, 5, 6, 7):
            baseline = dict(list(report.gate.SUITES.items())[:count])
            with patch.dict(report.gate.SUITES, baseline, clear=True):
                self.compare_surfaces({}, count)

    def compare_surfaces(self, extra, count):
        cells = {}
        for suite in report.gate.SUITES:
            for line, (version, profile, runner, phpunit) in report.gate.ROWS.items():
                versions = (('profile', profile), ('php', '8.' + runner[-1] + '.14'),
                            ('composer', '2.10.3'), ('phpunit', phpunit))
                cells[line, suite] = report.Cell('passed', version, versions)
        snapshot = report.Snapshot('a'*40, 42, '2026-12-30', cells)
        image = results.image(snapshot)
        self.assertEqual(image.count('>Passed<'), count * 3)
        english = SITE['catalog']('en')
        english.update({'matrix_' + key: value[0] for key, value in extra.items()})
        complete = results.table(snapshot, english)
        self.assertEqual(complete.count('<td>Passed</td>'), count * 3)
        for version, *_ in report.gate.ROWS.values():
            self.assertIn('>' + version + '<', complete)
            self.assertIn('>' + version + '<', image)
        for key, status in zip(cells, [*results.STATES, '<unknown>']):
            cells[key] = report.Cell(status)
        cells['2.4.9', 'graphql'] = report.Cell('passed', '2.4.9', (
            ('profile', 'm249'), ('php', '8.5.14'), ('composer', '2.10.3'), ('phpunit', '12.5.14'),
            ('cache', '9.2.2'), ('db', '12.3.4'), ('search', '3.10.0'), ('amqp', '4.3.9')))
        svg = results.image(snapshot)
        for lang in NAMES:
            text = SITE['catalog'](lang)
            text.update({'matrix_' + key: value[0] for key, value in extra.items()})
            with patch.dict(SITE['render'].__globals__, catalog=lambda lang: english):
                html = SITE['render'](lang, text, 'v1.3.0', snapshot=snapshot)
            article = html.split('id="compatibility">')[1].split('</article>')[0]
            page = Page(article)
            self.assertEqual(len(page.find('th', scope='col')), 4)
            self.assertEqual(len(page.find('th', scope='row')), count)
            if 'static' in report.gate.SUITES:
                self.assertIn(text['matrix_static'], article)
            if 'rest' in report.gate.SUITES:
                self.assertIn(text['matrix_rest'], article)
            if 'soap' in report.gate.SUITES:
                self.assertIn(text['matrix_soap'], article)
                self.assertIn('>SOAP<', svg)
            if 'functional' in report.gate.SUITES:
                self.assertIn(text['matrix_functional'], article)
                self.assertIn('>Functional<', svg)
            self.assertEqual(len(page.find('td')), count * 3)
            self.assertEqual(len(page.find('caption')), 1)
            self.assertIn(snapshot.url, article)
            self.assertIn(snapshot.url, results.destination(snapshot))
            for label in (snapshot.sha[:12], snapshot.date, '42', '2.4.9'):
                self.assertIn(label, svg)
                self.assertIn(label, article)
            for code in results.STATES:
                self.assertEqual(svg.count(f'>{code.capitalize()}<'),
                                 article.count(f'<td>{escape(text["matrix_" + code])}</td>'))
            for literal in ('<bdi dir="ltr">main ·', 'm249', 'PHP 8.5.14', 'Composer 2.10.3',
                            'PHPUnit 12.5.14', 'MariaDB 12.3.4', 'OpenSearch 3.10.0',
                            'RabbitMQ 4.3.9', 'Valkey 9.2.2', text['matrix_runtime'], text['matrix_run']):
                self.assertIn(literal, article)
            self.assertNotIn('unknown', article + svg)
            self.assertIn('/releases/tag/v1.3.0', html)
            self.assertIn({'pt-BR': '30/12/2026', 'ar': '30/12/2026', 'de': '30.12.2026',
                           'ja': '2026年12月30日'}.get(lang, 'UTC'), article)
            missing = results.table(report.Snapshot('', 0, '', {}), text)
            self.assertIn(text['matrix_workflow'], missing)
            self.assertNotIn('actions/runs/', missing)
            self.assertEqual(missing.count('<td>' + text['matrix_unavailable'] + '</td>'), count * 3)

    def test_ci_links(self):
        guide = 'docs/wiki/CI.md'
        workflow = 'examples/github-actions/m2t.yml'
        base = 'https://github.com/rocker-code/m2t/blob/main/'
        self.assertIn(base + guide, (ROOT / 'docs/wiki/Home.md').read_text())
        self.assertIn(base + workflow, (ROOT / guide).read_text())
        for destination in (guide, workflow):
            self.assertTrue((ROOT / destination).is_file())
            self.assertIn(f']({destination})', (ROOT / 'README.md').read_text())
        for lang, route in ROUTES.items():
            with self.subTest(lang=lang):
                html = (ROOT / 'site' / route.lstrip('/') / 'index.html').read_text()
                features = html.split('<section id="features">')[1].split('</section>')[0]
                text = SITE['catalog'](lang)
                self.assertIn('RC4', text['ci_text'])
                if direction(lang) == 'rtl':
                    for literal in ('Magento', 'GitHub Actions', 'RC4', 'YAML'):
                        self.assertIn(f'<bdi dir="ltr">{literal}</bdi>', features)
                features = without_isolates(features)
                self.assertIn(f"<h3>{escape(text['ci_title'])}</h3>", features)
                self.assertIn(f"<p>{escape(text['ci_text'])}</p>", features)
                for key, destination in [('ci_guide', guide), ('ci_yaml', workflow)]:
                    label = escape(text[key])
                    self.assertEqual(features.count(f'href="{base}{destination}"'), 1)
                    self.assertIn(f'href="{base}{destination}"><span>{label}</span></a>', features)

    def test_locale_coverage(self):
        self.assertEqual({k: v.route for k, v in SITE['LOCALES'].items()}, ROUTES)
        self.assertCountEqual([p.stem for p in SITE['SOURCE'].glob('*.json')], NAMES)
        self.assertCountEqual(
            (ROOT / 'site').rglob('index.html'),
            [ROOT / 'site' / route.lstrip('/') / 'index.html' for route in ROUTES.values()],
        )

    def assert_complete(self, texts):
        self.assertEqual(texts.keys(), SITE['catalog']('en').keys())
        self.assertEqual([k for k, v in texts.items() if not v.strip()], [])
        self.assertEqual(texts['heading'].count('{name}'), 1)
        self.assertEqual(texts['stable_version'].count('{version}'), 1)

    def test_translations_are_complete_before_fallback(self):
        for lang in NAMES:
            with self.subTest(lang=lang):
                texts = SITE['catalog'](lang)
                self.assert_complete(texts)
                self.assertIn('m2t --help', texts['notice'])
                for protocol in ('GraphQL', 'REST', 'SOAP'):
                    self.assertIn(protocol, texts['api_prompt'])
                for suite in ('GraphQL', 'REST', 'SOAP', 'MFTF'):
                    self.assertIn(suite, texts['answer_7'])
                self.assertIn('~/.composer/auth.json', texts['answer_5'])
                self.assertIn('src/', texts['answer_7'])
                for command in ('m2t git status', 'm2t git diff', 'm2t git diff --cached'):
                    self.assertIn(command, texts['changes_prompt'])

    def test_incomplete_catalog_fails_even_when_renderable(self):
        for value in (None, ' \n'):
            with self.subTest(value=value):
                texts = SITE['catalog']('es')
                if value is None:
                    del texts['menu']
                else:
                    texts['menu'] = value
                with self.assertRaises(AssertionError):
                    self.assert_complete(texts)
                self.assertIn('aria-label="Toggle navigation"', SITE['render']('es', texts))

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
        html = SITE['render']('es', {'stable_version': unsafe + ' {version}'}, 'v1.3.0')
        self.assertIn('aria-label="&quot;&gt;&lt;b&gt;&amp; v1.3.0"', html)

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
                path = ROOT / 'site' / ROUTES[lang].lstrip('/') / 'index.html'
                html = path.read_text(encoding='utf-8')
                text = SITE['catalog'](lang)
                page = Page(html)
                self.assertEqual(page.find('html'), [{'lang': lang, 'dir': direction(lang)}])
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
                self.assertEqual(len(page.find('p', **{'class': 'message'})), 11)
                self.assertEqual(len([a for _, a in page.tags if 'data-task' in a]), 9)
                if direction(lang) == 'rtl':
                    for literal in ('m2t git diff --cached', 'm2t --help', '~/.composer/auth.json',
                                    'https://github.com/rocker-code/m2t/blob/main/README.md'):
                        self.assertIn(f'<bdi dir="ltr">{literal}</bdi>', html)
                html = without_isolates(html)
                for key, value in text.items():
                    if key.endswith(('_prompt', '_outcome', '_detail', '_title')):
                        self.assertIn(escape(value), html, key)

    def test_header(self):
        for lang, route in ROUTES.items():
            with self.subTest(lang=lang):
                html = (ROOT / 'site' / route.lstrip('/') / 'index.html').read_text()
                header = html.split('<header>')[1].split('</header>')[0]
                self.assertEqual(Page(header.split('<button')[0]).find('a'), [{'href': '#top'}])
                self.assertNotIn('/releases/tag/', header)
                controls = header.split('</nav>')[1]
                text = SITE['catalog'](lang)
                git, language = controls.split('<details id="language">')
                self.assertEqual(Page(git).find('a'), [{
                    'class': 'git', 'href': 'https://github.com/rocker-code/m2t', 'aria-label': text['github'],
                }])
                page = Page(language)
                self.assertEqual(page.find('summary'), [{'aria-label': f"{text['language']}: {NAMES[lang]}"}])
                self.assertEqual(re.sub(r'<[^>]+>', '', controls.split('</summary>')[0]).strip(), '')
                self.assertEqual([a['lang'] for a in page.find('a')], list(NAMES))
                self.assertEqual([a['lang'] for a in page.find('a', **{'aria-current': 'page'})], [lang])
                self.assertEqual(re.findall(r'<a [^>]*>([^<]+)</a>', language), list(NAMES.values()))
                for a in page.find('a'):
                    code = a['lang']
                    self.assertEqual((a['href'], a['hreflang'], a['dir']), (ROUTES[code], code, direction(code)))

    def test_localized_release_link_next_to_logo(self):
        labels = {'en': 'Current stable version: {version}', 'pt-BR': 'Versão estável atual: {version}',
                  'es': 'Versión estable actual: {version}'}
        for lang in NAMES:
            with self.subTest(lang=lang):
                text = SITE['catalog'](lang)
                html = SITE['render'](lang, text, 'v1.3.0')
                intro = html.split('<header>')[1].split('<button')[0]
                label = labels.get(lang, text['stable_version']).replace('{version}', 'v1.3.0')
                self.assertEqual(Page(intro).find('a'), [
                    {'href': '#top'},
                    {'class': 'version', 'href': 'https://github.com/rocker-code/m2t/releases/tag/v1.3.0',
                     'aria-label': label, 'dir': 'ltr'},
                ])
                self.assertIn('>v1.3.0</a>', intro)
                self.assertIn(escape(text['notice']), without_isolates(html))

    def test_setup_without_javascript(self):
        for lang, route in ROUTES.items():
            with self.subTest(lang=lang):
                html = (ROOT / 'site' / route.lstrip('/') / 'index.html').read_text()
                setup = without_isolates(html.split('<section id="start">')[1].split('</section>')[0])
                text = SITE['catalog'](lang)
                prompts = [text[mode + '_prompt'] for mode in ('install', 'update')]
                for prompt in prompts:
                    self.assertIn('https://github.com/rocker-code/m2t/blob/main/README.md', prompt)
                    if lang == 'en':
                        self.assertIn(f'```text\n{prompt}\n```', (ROOT / 'README.md').read_text())
                commands = [f'curl -fsSL https://m2t.run/{mode}.sh | sh' for mode in ('install', 'update')]
                self.assertEqual(re.findall(r'class="message">([^<]*)<', setup),
                                 [escape(item) for item in prompts + commands])
                self.assertIn('https://github.com/rocker-code/m2t/blob/main/docs/installation-global.md', setup)
                for key in ('notice', 'requirements', 'optional', 'prefer_terminal'):
                    self.assertIn(escape(text[key]), setup)
                page = Page(setup)
                labels = [button['aria-label'] for button in page.find('button')]
                self.assertEqual(len(set(labels)), 4)
                self.assertEqual(len(page.find('p', role='status')), 4)
                for prefix in ('', 'command_'):
                    for mode in ('install', 'update'):
                        self.assertIn(text[prefix + 'copy'] + ': ' + text[prefix + mode + '_label'], labels)
                    for key in ('help', 'copied', 'manual'):
                        self.assertEqual(setup.count(escape(text[prefix + key])), 2)
