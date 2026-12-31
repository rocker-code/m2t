"""Render the checked-in Pages site with Python's standard library."""
import argparse
from html import escape
import json
import os
from pathlib import Path
import re
from string import Template
import subprocess
import sys
from textwrap import indent
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import distribution as dist


class Locale(NamedTuple):
    route: str
    name: str
    direction: str = 'ltr'


SOURCE = Path(__file__).resolve().parent
sys.path.insert(0, str(SOURCE))
SITE = SOURCE.parents[1] / 'site'
ORIGIN = 'https://m2t.run'
PROJECT_PROMPT = 'Use the m2t-setup skill to configure m2t for this project.'
LOCALES = {
    'en': Locale('/', 'English'),
    'pt-BR': Locale('/pt-br/', 'Português (Brasil)'),
    'es': Locale('/es/', 'Español'),
    'de': Locale('/de/', 'Deutsch'),
    'fr': Locale('/fr/', 'Français'),
    'it': Locale('/it/', 'Italiano'),
    'nl': Locale('/nl/', 'Nederlands'),
    'pl': Locale('/pl/', 'Polski'),
    'uk': Locale('/uk/', 'Українська'),
    'he': Locale('/he/', 'עברית', 'rtl'),
    'ja': Locale('/ja/', '日本語'),
    'ko': Locale('/ko/', '한국어'),
    'zh-Hans': Locale('/zh-hans/', '简体中文'),
    'ar': Locale('/ar/', 'العربية', 'rtl'),
    'ru': Locale('/ru/', 'Русский'),
    'hi': Locale('/hi/', 'हिन्दी'),
}
STEPS = ('prepare', 'run', 'iterate', 'dispose')
TASKS = ('unit', 'integration', 'api', 'e2e', 'php', 'changes', 'status', 'history', 'cleanup')


def catalog(lang):
    return json.loads((SOURCE / f'{lang}.json').read_text(encoding='utf-8'))


def stable_tag():
    try:
        pair, _, _ = dist.select_release(None)
    except (dist.TransferError, subprocess.TimeoutExpired, OSError, ValueError, TypeError,
            KeyError, AttributeError, RecursionError):
        # A missing or malformed public release must not prevent publication.
        return None
    return 'v' + pair['version']


def analytics_controls(lang, measurement_id):
    # Only the dedicated M2T stream may receive production traffic.
    if measurement_id != 'G-H1EC26H34Z':
        return '', ''
    labels = json.loads((SOURCE / 'analytics/labels.json').read_text(encoding='utf-8'))
    text = {key: escape(labels[lang][key]) for key in labels['en']}
    preferences = f'''
        <button type="button" id="preferences" hidden aria-controls="analytics">
          {text['preferences']} <span></span>
        </button>'''
    analytics = f'''
    <div id="analytics" role="region" aria-labelledby="purpose" hidden
         data-enabled="{text['enabled']}" data-disabled="{text['disabled']}">
      <p id="purpose">{text['purpose']}</p>
      <button type="button" value="yes">{text['accept']}</button>
      <button type="button" value="no">{text['reject']}</button>
    </div>
    <script src="/analytics.js" data-id="{measurement_id}"></script>'''
    return preferences, analytics


def localized_text(locale, translations):
    text = {}
    for key, original in catalog('en').items():
        if not original.strip():
            raise ValueError(f'Empty English source: {key}')
        value = translations.get(key, '')
        text[key] = escape(value if value.strip() else original)

    if locale.direction == 'rtl':
        for key in ('ci_text', 'ci_yaml', 'matrix_title'):
            text[key] = re.sub(r'GitHub Actions|Magento|RC4|YAML', r'<bdi dir="ltr">\g<0></bdi>', text[key])
        # Isolate punctuation in inline literals without adding clipboard characters.
        for key in ('install_prompt', 'update_prompt', 'changes_prompt', 'notice', 'answer_5', 'answer_7'):
            text[key] = re.sub(
                r'https://[a-zA-Z0-9./-]+|m2t git (?:status|diff(?: --cached)?)|m2t --help|~/\.composer/auth\.json|src/',
                r'<bdi dir="ltr">\g<0></bdi>', text[key],
            )
    return text


def setup_choices(text, analytics, terminal=False):
    setup = Template((SOURCE / 'setup.html').read_text(encoding='utf-8'))

    prefix = 'command_' if terminal else ''
    items = []
    for mode in ('install', 'update'):
        message = f'curl -fsSL {ORIGIN}/{mode}.sh | sh' if terminal else text[mode + '_prompt']
        items.append(setup.substitute(
            heading='', attributes='',
            marker=' data-install-prompt' if analytics and not terminal and mode == 'install' else '',
            label=text[prefix + mode + '_label'], tag='code' if terminal else 'p',
            message=message, action=text[prefix + 'copy'], help=text[prefix + 'help'],
            copied=text[prefix + 'copied'], manual=text[prefix + 'manual'],
        ).rstrip())
    return indent('\n'.join(items), ' ' * 12)


def project_setup(text, tag):
    # Reuse the approved Latest selection. Offline builds have no tag.
    if not tag or not re.fullmatch(r'v\d+\.\d+\.\d+', tag) or tuple(map(int, tag[1:].split('.'))) < (0, 4, 4):
        return ''
    setup = Template((SOURCE / 'setup.html').read_text(encoding='utf-8'))
    panel = setup.substitute(
        marker='', heading=' role="heading" aria-level="3"', label=text['project_label'],
        tag='p', attributes=' lang="en" dir="ltr"', message=PROJECT_PROMPT,
        action=text['copy'], help=text['project_help'],
        copied=text['project_copied'], manual=text['project_manual'],
    )
    return '\n' + indent(panel.rstrip(), ' ' * 12)


def render(lang, translations, tag=None, measurement_id=None, snapshot=None):
    preferences, analytics = analytics_controls(lang, measurement_id)
    locale = LOCALES[lang]
    text = localized_text(locale, translations)
    if snapshot is None:
        matrix = f'<p>{text["matrix_unavailable"]}</p>'
    else:
        import results
        matrix = results.table(snapshot, text)
    release_link = ''
    if tag:
        label = text['stable_version'].replace('{version}', tag)
        release_link = (f'\n      <a class="version" href="{dist.RELEASES}/tag/{tag}" '
                        f'aria-label="{label}" dir="ltr">{tag}</a>')

    stages = []
    for index, step in enumerate(STEPS, 1):
        stages.append(f'''<div data-step="{step}" data-label="{text[step + '_label']}">
  <span class="label">{text['step']} {index:02} / {len(STEPS):02}</span>
  <h3>{text[step + '_title']}</h3>
  <p>{text[step + '_detail']}</p>
</div>''')

    panel = Template((SOURCE / 'prompt.html').read_text(encoding='utf-8'))

    def prompt(task):
        label = text[task + '_label']
        return panel.substitute(
            text, label=label, heading=text['heading'].replace('{name}', label),
            message=text[task + '_prompt'], outcome=text[task + '_outcome'],
        ).rstrip()

    layout = Template((SOURCE / 'index.html').read_text(encoding='utf-8'))
    alternatives = {**LOCALES, 'x-default': LOCALES['en']}
    links = []
    for code, option in LOCALES.items():
        current = ' aria-current="page"' if code == lang else ''
        links.append(f'<a href="{option.route}" lang="{code}" hreflang="{code}" '
                     f'dir="{option.direction}"{current}>{option.name}</a>')
    return layout.substitute(
        text, lang=lang, direction=locale.direction, origin=ORIGIN, canonical=ORIGIN + locale.route,
        release_link=release_link, current=locale.name, languages=indent('\n'.join(links), ' ' * 10),
        alternates='\n'.join(
            f'    <link rel="alternate" hreflang="{code}" href="{ORIGIN}{option.route}" />'
            for code, option in alternatives.items()
        ),
        stages=indent('\n'.join(stages), ' ' * 16),
        examples=indent('\n'.join(map(prompt, TASKS)), ' ' * 14),
        preferences=preferences, analytics=analytics, matrix=matrix,
        setup_prompts=setup_choices(text, analytics), commands=setup_choices(text, analytics, terminal=True),
        project_setup=project_setup(text, tag),
    )


def pages(tag=None, measurement_id=None, snapshot=None):
    if snapshot is not None:
        import results
        yield SITE / 'compatibility.svg', results.image(snapshot)
        yield SITE / 'compatibility-run.html', results.destination(snapshot)
    for lang, locale in LOCALES.items():
        yield SITE / locale.route.lstrip('/') / 'index.html', render(lang, catalog(lang), tag, measurement_id, snapshot)
    locations = '\n'.join(f'  <url><loc>{ORIGIN}{locale.route}</loc></url>' for locale in LOCALES.values())
    yield SITE / 'sitemap.xml', f'''<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
{locations}
</urlset>
'''


def deployment():
    from matrix_report import collect
    snapshot = collect(os.environ.pop('GH_TOKEN', ''))
    return pages(stable_tag(), os.getenv('GA_MEASUREMENT_ID'), snapshot)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pages', action='store_true', help='Look up main results and the stable release for deployment')
    args = parser.parse_args()
    output = deployment() if args.pages else pages()
    for path, content in output:
        path.parent.mkdir(exist_ok=True)
        path.write_text(content, encoding='utf-8')
