"""Exercise the macOS login cache without loading a real shell profile."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(sys.platform == 'darwin', 'uses macOS stat')
class ShellCacheTests(unittest.TestCase):
    def setUp(self):
        space = tempfile.TemporaryDirectory(prefix='shell test ')
        self.addCleanup(space.cleanup)
        self.home = Path(space.name)
        self.cache = self.home / '.cache/dot/shell'
        self.tool = self.home / 'zoxide'
        self.tool.write_text('#!/bin/sh\necho "echo ok"\n')
        self.tool.chmod(0o700)

    def generate(self, shell='zsh'):
        return subprocess.check_output(
            ['/bin/bash', ROOT / 'scripts/shell-init.sh', shell],
            env={'HOME': str(self.home), 'PATH': f'{self.home}:/usr/bin:/bin'},
            text=True, stderr=subprocess.DEVNULL,
        ).splitlines()

    def test_failed_refresh_never_sources_stale_code(self):
        target = self.cache / 'zoxide-init.zsh'
        self.assertEqual(self.generate(), [str(target)])
        self.assertEqual(target.stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.cache.stat().st_mode & 0o777, 0o700)
        os.utime(target, (1, 1))
        self.tool.write_text('#!/bin/sh\necho "if"\n')
        self.assertEqual(self.generate(), [])
        self.assertEqual(target.read_text(), 'echo ok\n')
        self.assertEqual(list(self.cache.iterdir()), [target])

    def test_symlinks_and_writable_cache_are_skipped(self):
        self.cache.mkdir(parents=True)
        target = self.cache / 'zoxide-init.fish'
        target.symlink_to(self.tool)
        self.assertEqual(self.generate('fish'), [])
        self.assertTrue(target.is_symlink())
        self.cache.chmod(0o777)
        self.assertEqual(self.generate(), [])
