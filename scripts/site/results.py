"""Static presentations of one validated, public matrix snapshot."""
from datetime import date
from html import escape

from matrix_report import Cell, WORKFLOW, gate

WORKFLOW_URL = f'https://github.com/rocker-code/m2t/actions/workflows/{WORKFLOW}'
STATES = ('passed', 'failed', 'running', 'cancelled', 'error', 'stale', 'unavailable')
PRODUCTS = dict(php='PHP', composer='Composer', phpunit='PHPUnit', db='MariaDB',
                search='OpenSearch', amqp='RabbitMQ', cache='Valkey', mftf='MFTF',
                codeception='Codeception', webdriverModule='module-webdriver', phpWebdriver='php-webdriver',
                browserVersion='Chromium', driverVersion='ChromeDriver')


def state(cell):
    return cell.state if cell.state in STATES else 'unavailable'


def columns(snapshot):
    for line in gate.ROWS:
        yield next((cell.patch for (key, _), cell in snapshot.cells.items()
                    if key == line and cell.patch), line)


def rows(snapshot):
    for suite in gate.SUITES:
        yield suite, [snapshot.cells.get((line, suite), Cell()) for line in gate.ROWS]


def image(snapshot):
    """No remote references, per-cell caching, scripts or embedded links."""
    height = 105 + 38 * len(gate.SUITES)
    identity = (f'main · {snapshot.sha[:12]} · {snapshot.date} UTC · Run {snapshot.run}'
                if snapshot.url else 'main · Results unavailable')
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="600" height="{height}" '
        f'viewBox="0 0 600 {height}" role="img">',
        f'<title>Magento compatibility · {escape(identity)}</title>',
        '<rect width="100%" height="100%" rx="10" fill="#151515"/>',
        '<g font-family="Arial, sans-serif" font-size="18" fill="#fff">',
        f'<text x="20" y="32" fill="#ff914f">{escape(identity)}</text>',
    ]
    table = [('Suite', list(columns(snapshot)))]
    for suite, cells in rows(snapshot):
        table.append((gate.SUITES[suite][0], [state(c).capitalize() for c in cells]))
    for index, (label, values) in enumerate(table):
        y = 73 + 38 * index
        parts.append(f'<path d="M20 {y-26}h560" stroke="#454545"/>')
        parts.append(f'<text x="20" y="{y}" font-weight="bold">{escape(label)}</text>')
        for x, value in zip((219, 365, 511), values, strict=True):
            parts.append(f'<text x="{x}" y="{y}" text-anchor="middle">{escape(value)}</text>')
    return '\n'.join([*parts, '</g></svg>', ''])


def destination(snapshot):
    url = snapshot.url or WORKFLOW_URL
    redirect = f'<meta http-equiv="refresh" content="0;url={url}">' if snapshot.url else ''
    label = f'View run {snapshot.run}' if snapshot.url else 'Results unavailable. View workflow'
    return (f'<!doctype html><html lang="en"><meta charset="utf-8">{redirect}'
            f'<title>Magento compatibility</title><a href="{url}">{label}</a></html>\n')


def source(snapshot, text):
    if not snapshot.url:
        return f'{text["matrix_unavailable"]} · <a href="{WORKFLOW_URL}">{text["matrix_workflow"]}</a>'
    day = date.fromisoformat(snapshot.date).strftime(text['matrix_date'])
    return (f'<bdi dir="ltr">main · {snapshot.sha[:12]}</bdi> · '
            f'<time dir="ltr" datetime="{snapshot.date}">{day} UTC</time> · '
            f'<a href="{snapshot.url}">{text["matrix_run"]} <bdi dir="ltr">{snapshot.run}</bdi></a>')


def runtime(label, cell, text):
    versions = ' · '.join(f'{PRODUCTS[key]} {escape(value)}'
                          for key, value in cell.versions if key in PRODUCTS)
    profile = escape(dict(cell.versions)['profile'])
    return (f'<li><strong>{label} · <bdi dir="ltr">{escape(cell.patch)}</bdi></strong>'
            f'<br>{text["matrix_profile"]} <bdi dir="ltr">{profile} · {versions}</bdi></li>')


def table(snapshot, text):
    lines = [f'<p>{source(snapshot, text)}</p>', '<table>',
             f'<caption>{text["matrix_scope"]}</caption>',
             f'<thead><tr><th scope="col">{text["matrix_suite"]}</th>']
    for patch in columns(snapshot):
        lines.append(f'<th scope="col"><bdi dir="ltr">{escape(patch)}</bdi></th>')
    lines.append('</tr></thead><tbody>')
    details = []
    for suite, cells in rows(snapshot):
        label = text['matrix_' + suite]
        lines.append(f'<tr><th scope="row">{label}</th>')
        for cell in cells:
            lines.append(f'<td>{text["matrix_" + state(cell)]}</td>')
            if cell.versions:
                details.append(runtime(label, cell, text))
        lines.append('</tr>')
    lines.append('</tbody></table>')
    if details:
        lines.extend([f'<details><summary>{text["matrix_runtime"]}</summary><ul>',
                      *details, '</ul></details>'])
    return '\n'.join(lines)
