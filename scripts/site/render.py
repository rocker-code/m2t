"""Render the checked-in Pages site with Python's standard library."""
from html import escape
import json
from pathlib import Path
from string import Template
from textwrap import indent

SOURCE = Path(__file__).resolve().parent
SITE = SOURCE.parents[1] / 'site'
ORIGIN = 'https://m2t.run'
LOCALES = {'en': '/', 'pt-BR': '/pt-br/', 'es': '/es/'}
NAMES = {'en': 'English', 'pt-BR': 'Português (Brasil)', 'es': 'Español'}
STEPS = ('prepare', 'run', 'iterate', 'dispose')
TASKS = ('unit', 'integration', 'api', 'e2e', 'php', 'changes', 'status', 'history', 'cleanup')


def catalog(lang):
    return json.loads((SOURCE / f'{lang}.json').read_text(encoding='utf-8'))


def render(lang, translations):
    text = {}
    for key, original in catalog('en').items():
        if not original.strip():
            raise ValueError(f'Empty English source: {key}')
        value = translations.get(key, '')
        text[key] = escape(value if value.strip() else original)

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

    setup = Template((SOURCE / 'setup.html').read_text(encoding='utf-8'))

    def choices(terminal=False):
        prefix = 'command_' if terminal else ''
        items = []
        for mode in ('install', 'update'):
            message = f'curl -fsSL {ORIGIN}/{mode}.sh | sh' if terminal else text[mode + '_prompt']
            items.append(setup.substitute(
                label=text[prefix + mode + '_label'], tag='code' if terminal else 'p',
                message=message, action=text[prefix + 'copy'], help=text[prefix + 'help'],
                copied=text[prefix + 'copied'], manual=text[prefix + 'manual'],
            ).rstrip())
        return indent('\n'.join(items), ' ' * 12)

    layout = Template((SOURCE / 'index.html').read_text(encoding='utf-8'))
    alternatives = {**LOCALES, 'x-default': LOCALES['en']}
    links = []
    for code, route in LOCALES.items():
        current = ' aria-current="page"' if code == lang else ''
        links.append(f'<a href="{route}" lang="{code}" hreflang="{code}"{current}>{NAMES[code]}</a>')
    return layout.substitute(
        text, lang=lang, origin=ORIGIN, canonical=ORIGIN + LOCALES[lang],
        current=NAMES[lang], languages=indent('\n'.join(links), ' ' * 12),
        alternates='\n'.join(
            f'    <link rel="alternate" hreflang="{code}" href="{ORIGIN}{route}" />'
            for code, route in alternatives.items()
        ),
        stages=indent('\n'.join(stages), ' ' * 16),
        examples=indent('\n'.join(map(prompt, TASKS)), ' ' * 14),
        setup_prompts=choices(), commands=choices(terminal=True),
    )


def pages():
    for lang, route in LOCALES.items():
        yield SITE / route.lstrip('/') / 'index.html', render(lang, catalog(lang))
    locations = '\n'.join(f'  <url><loc>{ORIGIN}{path}</loc></url>' for path in LOCALES.values())
    yield SITE / 'sitemap.xml', f'''<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
{locations}
</urlset>
'''


if __name__ == '__main__':
    for path, content in pages():
        path.parent.mkdir(exist_ok=True)
        path.write_text(content, encoding='utf-8')
