#!/usr/bin/env python3
"""Validate and package the offline game. No hosting or publication is performed."""
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
VERSION = (ROOT / 'VERSION').read_text().strip()

class AssetAudit(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.sources = []
    def handle_starttag(self, tag, attrs):
        values = dict(attrs)
        if 'id' in values:
            if values['id'] in self.ids:
                raise ValueError('Duplicate HTML id: ' + values['id'])
            self.ids.add(values['id'])
        for key in ('src', 'href'):
            if key in values:
                self.sources.append(values[key])

def main():
    if not re.fullmatch(r'\d+\.\d+\.\d+', VERSION):
        raise ValueError('VERSION must contain a semantic version')
    source = (ROOT / 'index.html').read_text()
    source_hash = hashlib.sha256((ROOT / 'index.html').read_bytes()).hexdigest()
    audit = AssetAudit()
    audit.feed(source)
    for url in audit.sources:
        if '://' in url or url.startswith('//'):
            raise ValueError('External resource: ' + url)
        if not url.startswith(('#', 'data:')) and not (ROOT / url).is_file():
            raise ValueError('Missing resource: ' + url)
    for required in ('game', 'overlay', 'panel', 'hud', 'tutorial', 'toast'):
        if required not in audit.ids:
            raise ValueError('Missing UI element: ' + required)
    for forbidden in ('fetch(', 'XMLHttpRequest', 'WebSocket(', 'sendBeacon('):
        if forbidden in source:
            raise ValueError('Unexpected network API: ' + forbidden)
    report_path = ROOT / 'docs/acceptance-results.json'
    if '--skip-tests' not in sys.argv:
        subprocess.run([sys.executable, str(ROOT / 'tests/run_tests.py'), '--routes', '--report', str(report_path)], cwd=ROOT, check=True)
    report = json.loads(report_path.read_text())
    if report.get('version') != VERSION or report.get('source_sha256') != source_hash:
        raise ValueError('Acceptance report is stale. Run the full tests first.')
    if not report.get('tests') or not all(case['ok'] for case in report['tests']) or len(report.get('routes', [])) != 8:
        raise ValueError('A complete successful acceptance report is required.')
    names = [
        'index.html', 'README.md', 'VERSION', 'assets/catacombs-panorama.png',
        'docs/Техническое_задание.docx', 'docs/Описание_программы.md',
        'docs/Проверка_по_ТЗ.md', 'docs/Маршрут_прохождения.md',
        'docs/Изменения_1.2.0.md', 'docs/acceptance-results.json',
        'tests/run_tests.py', 'tests/browser_mock.js', 'tests/features.js',
        'tests/reliability.js', 'tests/routes.js', 'tests/test_release.py', 'tools/build_release.py',
    ]
    names.extend(['tools/create_gost_docs.py', 'tools/native_pdf.py'])
    names.extend(str(path.relative_to(ROOT)) for path in sorted((ROOT / 'docs/gost').glob('*')) if path.is_file())
    for name in names:
        if not (ROOT / name).is_file():
            raise ValueError('Missing release file: ' + name)
    output = ROOT / 'release'
    output.mkdir(exist_ok=True)
    archive = output / f'phantom-last-score-{VERSION}.zip'
    with zipfile.ZipFile(archive, 'w', compression=zipfile.ZIP_DEFLATED) as zipped:
        for name in names:
            info = zipfile.ZipInfo('phantom-last-score/' + name, date_time=(2026, 11, 29, 12, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o100644 << 16
            zipped.writestr(info, (ROOT / name).read_bytes())
    with zipfile.ZipFile(archive) as zipped:
        assert zipped.testzip() is None
        assert len(zipped.namelist()) == len(names)
        for name in names:
            assert zipped.read('phantom-last-score/' + name) == (ROOT / name).read_bytes()
    sums = [f'{hashlib.sha256(file.read_bytes()).hexdigest()}  {file.name}' for file in sorted(output.glob('phantom-last-score-*.zip'))]
    (output / 'SHA256SUMS.txt').write_text('\n'.join(sums) + '\n')
    print(f'Ready: {archive.name} ({len(names)} files, {archive.stat().st_size} bytes)')
    print('Offline resources, exact-source acceptance report and ZIP integrity verified.')
    print('Nothing was published.')

if __name__ == '__main__':
    main()
