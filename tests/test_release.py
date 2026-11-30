#!/usr/bin/env python3
"""Check that the release builder refuses stale or failed acceptance reports."""
import hashlib
import json
from pathlib import Path
import runpy
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]

class ReleaseGuards(unittest.TestCase):
    def check_rejected(self, report, reason):
        with tempfile.TemporaryDirectory(prefix='phantom-release-test-') as folder:
            root = Path(folder)
            (root / 'index.html').write_bytes((ROOT / 'index.html').read_bytes())
            (root / 'docs').mkdir()
            (root / 'docs/acceptance-results.json').write_text(json.dumps(report))
            namespace = runpy.run_path(str(ROOT / 'tools/build_release.py'))
            main = namespace['main']
            main.__globals__['ROOT'] = root
            original = sys.argv
            try:
                sys.argv = ['build_release.py', '--skip-tests']
                with self.assertRaisesRegex(ValueError, reason):
                    main()
                self.assertFalse((root / 'release').exists())
            finally:
                sys.argv = original

    def test_stale_source_is_rejected_before_packaging(self):
        self.check_rejected({'version': (ROOT / 'VERSION').read_text().strip(), 'source_sha256': '0' * 64}, 'stale')

    def test_failed_tests_are_rejected_before_packaging(self):
        self.check_rejected({'version': (ROOT / 'VERSION').read_text().strip(),
                             'source_sha256': hashlib.sha256((ROOT / 'index.html').read_bytes()).hexdigest(),
                             'tests': [{'ok': False}], 'routes': [{}] * 8}, 'successful')

if __name__ == '__main__':
    unittest.main()
