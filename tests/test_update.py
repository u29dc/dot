"""Exercise both update paths without running Homebrew, sudo or Codex."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
EMPTY = '{"formulae":[],"casks":[]}'
MIXED = '{"formulae":[{"name":"python@3.14"}],"casks":[{"name":"manual"},{"token":"auto"}]}'
INFO = '''{"casks":[
    {"token":"manual","artifacts":[{"installer":[{"manual":"install.pkg"}]}]},
    {"token":"auto","artifacts":[{"app":["Automatic.app"]}]}
]}'''
SCRIPT = r'''
set -euo pipefail
source "$DOTFILES_DIR/shell/zsh/functions/update.sh"
brew() {
    echo "$*" >>"$HOME/log"
    case "$1" in
        update) return "$REFRESH" ;;
        outdated)
            [ "$*" = "outdated --greedy --json=v2" ] || return 2
            [ "$HOMEBREW_NO_AUTO_UPDATE" = 1 ] || return 2
            if [ -e "$HOME/upgraded" ]; then echo "$AFTER"; else echo "$BEFORE"; fi ;;
        info) echo "$INFO" ;;
        upgrade) touch "$HOME/upgraded"; return "$RESULT" ;;
        tap) echo homebrew/core ;;
    esac
}
sudo() { echo sudo >>"$HOME/log"; }
upd_codex_postflight() { echo postflight >>"$HOME/log"; }
upd "$@"
'''


class UpdateTests(unittest.TestCase):
    def run_update(self, *args, before=EMPTY, after=EMPTY, info=INFO, refresh=0, result=0, code=0):
        with tempfile.TemporaryDirectory() as directory:
            log = Path(directory) / 'log'
            log.touch()
            env = dict(HOME=directory, TMPDIR=directory, PATH=os.environ['PATH'], DOTFILES_DIR=str(ROOT),
                       BEFORE=before, AFTER=after, INFO=info, REFRESH=str(refresh), RESULT=str(result))
            run = subprocess.run(['/bin/bash', '-c', SCRIPT, 'test', *args], env=env, capture_output=True, text=True)
            self.assertEqual(run.returncode, code, run.stdout + run.stderr)
            return log.read_text().splitlines(), run.stdout

    def test_noop_does_not_repeat_inventory(self):
        calls, _ = self.run_update()
        self.assertEqual(calls, ['update', 'outdated --greedy --json=v2', 'autoremove', 'cleanup -s --prune=all', 'postflight'])

    def test_check_never_upgrades_or_asks_for_sudo(self):
        calls, output = self.run_update('--check', before=MIXED)
        self.assertEqual(calls, ['outdated --greedy --json=v2', 'info --cask --json=v2 manual auto'])
        self.assertIn('Manual-install casks (1): manual', output)

    def test_quick_verifies_changes_and_skips_manual_installers(self):
        calls, _ = self.run_update('--quick', before=MIXED)
        self.assertEqual([c for c in calls if c.startswith('upgrade')], ['upgrade --formula', 'upgrade --cask --greedy auto'])
        self.assertEqual(calls.count('outdated --greedy --json=v2'), 2)
        self.assertNotIn('postflight', calls)
        self.assertNotIn('autoremove', calls)

    def test_incomplete_inventory_stops_before_mutation(self):
        for before, info in [('', INFO), ('{}', INFO), ('invalid', INFO), (MIXED, EMPTY),
                             ('{"formulae":[],"casks":[{"token":"--force"}]}', INFO)]:
            with self.subTest(before=before):
                calls, _ = self.run_update(before=before, info=info, code=1)
                self.assertFalse(any(c.startswith(('upgrade', 'sudo', 'cleanup')) for c in calls))

    def test_failure_interrupt_and_stale_packages(self):
        self.assertEqual(self.run_update('--unknown', code=2)[0], [])
        self.assertEqual(self.run_update(refresh=1, code=1)[0], ['update'])
        calls, _ = self.run_update(before=MIXED, result=130, code=130)
        self.assertEqual(calls[-1], 'upgrade --formula')
        self.run_update(before=MIXED, result=1, code=1)
        _, output = self.run_update(before=MIXED, after=MIXED, code=1)
        self.assertIn('Remaining casks (1): auto', output)
