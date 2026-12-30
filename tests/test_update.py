"""Exercise both update paths without running Homebrew, sudo or Codex."""
import json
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
            [ "$*" = "outdated --greedy-latest --json=v2" ] || return 2
            [ "$HOMEBREW_NO_AUTO_UPDATE" = 1 ] || return 2
            if [ -e "$HOME/upgraded" ]; then echo "$AFTER"; else echo "$BEFORE"; fi ;;
        info) echo "$INFO" ;;
        upgrade)
            [ "$HOMEBREW_NO_INSTALL_CLEANUP" = 1 ] || return 2
            touch "$HOME/upgraded"; return "$RESULT" ;;
        tap) echo homebrew/core ;;
    esac
}
bun() {
    [ "$*" = "--no-env-file outdated --no-progress" ] || return 1
    echo "checked dot tools"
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
            env = dict(HOME=directory, HOMEBREW_PREFIX=directory, TMPDIR=directory, PATH=os.environ['PATH'], DOTFILES_DIR=str(ROOT),
                       BEFORE=before, AFTER=after, INFO=info, REFRESH=str(refresh), RESULT=str(result))
            run = subprocess.run(['/bin/bash', '-c', SCRIPT, 'test', *args], env=env, capture_output=True, text=True)
            self.assertEqual(run.returncode, code, run.stdout + run.stderr)
            return log.read_text().splitlines(), run.stdout

    def test_noop_does_not_repeat_inventory(self):
        calls, output = self.run_update()
        self.assertIn('checked dot tools', output)
        for mode in ('--quick', '--check'):
            self.assertNotIn('checked dot tools', self.run_update(mode)[1])
        self.assertEqual(calls, ['update', 'outdated --greedy-latest --json=v2', 'autoremove', 'cleanup -s --prune=all', 'postflight'])

    def test_check_never_upgrades_or_asks_for_sudo(self):
        calls, output = self.run_update('--check', before=MIXED)
        self.assertEqual(calls, ['outdated --greedy-latest --json=v2', 'info --cask --json=v2 manual auto'])
        self.assertIn('Manual-install casks (1): manual', output)

    def test_quick_verifies_changes_and_skips_manual_installers(self):
        calls, _ = self.run_update('--quick', before=MIXED)
        self.assertEqual([c for c in calls if c.startswith('upgrade')], ['upgrade --formula', 'upgrade --cask --greedy-latest auto'])
        self.assertEqual(calls.count('outdated --greedy-latest --json=v2'), 2)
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

    def test_failed_or_unverified_upgrade_keeps_recovery_files(self):
        for after, result in [(EMPTY, 1), (MIXED, 0), ('invalid', 0)]:
            with self.subTest(after=after, result=result):
                calls, _ = self.run_update(before=MIXED, after=after, result=result, code=1)
                self.assertNotIn('autoremove', calls)
                self.assertFalse(any(c.startswith('cleanup') for c in calls))
                if result:
                    self.assertNotIn('sudo', calls)
                    self.assertFalse(any(c.startswith('upgrade --cask') for c in calls))

    def test_untrusted_inventory_and_bad_installer_data_stop_before_upgrade(self):
        for token in ('../app', 'bad/../app', 'app\\n', 'app//token', '--force'):
            invalid = json.dumps({'formulae': [], 'casks': [{'token': token}]})
            calls, _ = self.run_update(before=invalid, code=1)
            self.assertEqual(calls, ['update', 'outdated --greedy-latest --json=v2'])
        duplicate = '{"formulae":[{"name":"a"},{"name":"a"}],"casks":[]}'
        self.run_update(before=duplicate, code=1)
        for artifacts in ([], [None], [{}], [{'installer': None}], [{'installer': [None]}]):
            info = json.loads(INFO)
            info['casks'][1]['artifacts'] = artifacts
            calls, _ = self.run_update(before=MIXED, info=json.dumps(info), code=1)
            self.assertFalse(any(c.startswith(('sudo', 'upgrade', 'cleanup', 'autoremove')) for c in calls))

    def test_verification_precedes_cleanup_and_quick_skips_idle_work(self):
        calls, _ = self.run_update(before=MIXED)
        self.assertLess(calls.index('upgrade --formula'), calls.index('sudo'))
        self.assertLess(max(i for i, c in enumerate(calls) if c.startswith('outdated')), calls.index('autoremove'))
        self.assertEqual(self.run_update('--quick')[0], ['update', 'outdated --greedy-latest --json=v2'])

    def test_brew_manages_bundle_versions_and_latest_downloads(self):
        before = '{"formulae":[],"casks":[{"token":"app@nightly"},{"token":"font"}]}'
        info = """{"casks":[
            {"token":"app@nightly","auto_updates":true,"artifacts":[{"app":["Example.app"]}]},
            {"token":"font","version":"latest","artifacts":[{"pkg":["font.pkg"]}]}
        ]}"""
        calls, _ = self.run_update('--quick', before=before, info=info)
        self.assertIn('upgrade --cask --greedy-latest app@nightly font', calls)
        self.assertEqual(calls.count('outdated --greedy-latest --json=v2'), 2)

    def test_cleanup_guard_is_scoped_to_an_unwritable_old_keg(self):
        with tempfile.TemporaryDirectory() as directory:
            prefix = Path(directory)
            active = prefix / 'Cellar/sample/2.0/bin'
            old = prefix / 'Cellar/sample/1.0/bin'
            for path in (active, old):
                path.mkdir(parents=True)
                (path / 'sampled').touch(mode=0o755)
            (prefix / 'opt').mkdir()
            (prefix / 'opt/sample').symlink_to(active.parent)
            env = dict(HOME=directory, HOMEBREW_PREFIX=directory, TMPDIR=directory, PATH=os.environ['PATH'],
                       DOTFILES_DIR=str(ROOT), HOMEBREW_NO_CLEANUP_FORMULAE='keep',
                       BEFORE=EMPTY, AFTER=EMPTY, INFO=INFO, REFRESH='0', RESULT='0')
            script = SCRIPT.replace('echo "$*" >>', 'echo "$HOMEBREW_NO_CLEANUP_FORMULAE $*" >>')
            script += 'test "$HOMEBREW_NO_CLEANUP_FORMULAE" = keep\n'
            try:
                active.chmod(0o555)
                for mode, expected in [(0o755, 'keep'), (0o555, 'keep,sample')]:
                    old.chmod(mode)
                    if mode == 0o555 and os.access(old, os.W_OK):
                        self.skipTest('Privileged test runner can write mode 0555 directories')
                    log = prefix / 'log'
                    log.write_text('')
                    subprocess.run(['/bin/bash', '-c', script], env=env, check=True, capture_output=True)
                    self.assertIn(expected + ' cleanup -s --prune=all', log.read_text().splitlines())
            finally:
                for path in (active, old):
                    path.chmod(0o755)

    def test_codex_diagnostics_are_read_only_and_fail_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            cli = Path(directory) / 'bin/codex'
            cli.parent.mkdir()
            cli.write_text("""#!/bin/bash
echo "$*" >>"$HOME/log"
case "$*" in
    'login status') exit 0 ;;
    'doctor --json') echo "$REPORT"; exit "$DOCTOR_RC" ;;
    *) exit 1 ;;
esac
""")
            cli.chmod(0o755)
            script = '''set -euo pipefail
source "$DOTFILES_DIR/shell/zsh/functions/update.sh"
zsh() { echo "$HOMEBREW_PREFIX/bin/codex"; }
upd_codex_postflight
'''
            for report, rc, expected in [('{"overallStatus":"warning"}', 0, 0), ('{"overallStatus":"ok"}', 0, 0),
                                         ('{"overallStatus":"error"}', 0, 1), ('{}', 0, 1), ('bad json', 0, 1),
                                         ('{"overallStatus":"ok"}', 1, 1)]:
                with self.subTest(report=report, rc=rc):
                    env = dict(HOME=directory, HOMEBREW_PREFIX=directory, PATH=os.environ['PATH'],
                               DOTFILES_DIR=str(ROOT), REPORT=report, DOCTOR_RC=str(rc))
                    log = Path(directory) / 'log'
                    log.write_text('')
                    run = subprocess.run(['/bin/bash', '-c', script], env=env, capture_output=True, text=True)
                    self.assertEqual(run.returncode, expected, run.stdout + run.stderr)
                    self.assertEqual(log.read_text().splitlines(), ['login status', 'doctor --json'])
                    if 'warning' in report:
                        self.assertIn('[WARN]', run.stdout)
