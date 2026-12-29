"""Test the offline source/version checks with a genuine synthetic Git snapshot."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import check_ci_sources as ci


class GitSnapshotTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.old = Path.cwd()
        os.chdir(self.temp.name)
        self.addCleanup(os.chdir, self.old)
        self.root = Path('programmas/handbal-live')
        self.root.mkdir(parents=True)
        self.run_git('init', '-q')
        self.run_git('config', 'user.email', 'test@example.invalid')
        self.run_git('config', 'user.name', 'CI test')
        self.put('index.html', '<script src="shared.js?v=1"></script>')
        self.put('shared.js', 'const value = 1;')
        self.commit()
        self.base = self.run_git('rev-parse', 'HEAD').strip()

    def run_git(self, *args):
        return subprocess.check_output(['git', *args], text=True)

    def put(self, name, content):
        (self.root / name).write_text(content, encoding='utf-8')

    def commit(self):
        self.run_git('add', '.')
        self.run_git('commit', '-qm', 'fixture')

    def test_reject_unchanged_version_before_merge(self):
        self.put('shared.js', 'const value = 2;')
        self.commit()
        with patch.object(ci.publish, 'validate'), self.assertRaisesRegex(ValueError, 'versie v=1'):
            ci.validate_sources(self.base)

    def test_accept_updated_version_without_ftp(self):
        self.put('shared.js', 'const value = 2;')
        self.put('index.html', '<script src="shared.js?v=2"></script>')
        self.commit()
        with patch.object(ci.publish, 'validate'):
            ci.validate_sources(self.base)

    def test_missing_asset_is_not_silently_accepted(self):
        self.put('index.html', '<script src="missing.js?v=1"></script>')
        self.commit()
        with patch.object(ci.publish, 'validate'), self.assertRaisesRegex(ValueError, 'asset ontbreekt'):
            ci.validate_sources(self.base)


if __name__ == '__main__':
    unittest.main()
