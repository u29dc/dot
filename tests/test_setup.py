"""Check workstation setup with isolated settings and homes."""
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class SetupTests(unittest.TestCase):
    def test_legacy_work_profile_loads_the_shared_apps_without_personal_or_env_edits(self):
        script = '''
set -eu
source "$1/scripts/lib/progress.sh"
source "$1/scripts/lib/env.sh"
DOTFILES_DIR="$HOME"
DOT_ENV_FILE="$HOME/setup.env"
initialize_setup_environment
printf '%s\\n' "$DOT_BREWFILES"
'''
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            setup = home / 'setup.env'
            local = home / 'homebrew/Brewfile.local'
            local.parent.mkdir()
            original = 'DOT_BREWFILES="homebrew/Brewfile.local"\n'
            setup.write_text(original)
            for existing in (False, True):
                if existing:
                    local.write_text('# only local apps\n')
                result = subprocess.run(['/bin/bash', '-c', script, 'test', str(ROOT)], env=dict(HOME=directory, PATH=os.environ['PATH']),
                                        capture_output=True, text=True, check=True)
                layers = 'homebrew/Brewfile.primary' + (':homebrew/Brewfile.local' if existing else '')
                self.assertEqual(result.stdout.splitlines()[-1], layers)
                self.assertEqual(setup.read_text(), original)
                self.assertEqual(local.exists(), existing)

    def test_shared_app_inventory(self):
        def packages(layer, kind):
            result = subprocess.run(['brew', 'bundle', 'list', '--' + kind, '--file', str(ROOT / 'homebrew' / ('Brewfile.' + layer))],
                                    capture_output=True, text=True, check=True)
            names = result.stdout.splitlines()
            self.assertEqual(len(names), len(set(names)))
            return set(names)

        casks = packages('primary', 'cask')
        formulae = packages('primary', 'formula')
        self.assertTrue({'betterdisplay', 'tailscale-app', 'cursor-cli', 'grok-build-app', 'rex-app', 'vercel'} <= casks)
        if not Path('/Applications/T3 Code (Nightly).app').is_dir():
            self.assertIn('t3-code@nightly', casks)
        self.assertEqual(packages('personal', 'mas'), {'Dropover', 'Folder Preview', 'Keystroke Pro'})
        self.assertFalse(packages('primary', 'mas'))
        self.assertEqual(len(casks & {'ghostty', 'ghostty@tip'}), 1)
        self.assertTrue({'pipx', 'bitwarden-cli'} <= formulae)
        self.assertNotIn('vercel', formulae)
        work = packages('isembard', 'cask')
        personal = packages('personal', 'cask')
        self.assertTrue({'bitwarden', 'slack'} <= work)
        self.assertIn('linear', personal)
        self.assertFalse(casks & (work | personal))
        self.assertFalse(work & personal)
        self.assertFalse((work | personal | casks) & {'t3-code', 'arc', 'obsidian', 'cleanmymac', 'privileges'})
        self.assertFalse(formulae & packages('personal', 'formula'))

    def test_brew_migrations_preserve_channels_and_restore_vercel_on_failure(self):
        script = '''
set -eu
source "$1/scripts/lib/progress.sh"
source "$1/scripts/lib/brew.sh"
DOT_BREWFILE_LOADED=layer
DOT_BREWFILE_CASKS="$(printf '%s\\n' vercel "$SELECTED")"
DOT_BREWFILE_FORMULAE=""
brew() {
    case "$*" in
        "--prefix") echo "$HOME" ;;
        "list --cask --versions "*) [ "$4" = 1password@beta ] ;;
        *) echo "$*" >> "$HOME/commands"; [ "$1" != "$FAIL_ON" ] ;;
    esac
}
prepare_brewfile_migrations layer
'''
        fetch, unlink = 'fetch --cask vercel', 'unlink --formula vercel'
        install, restore = 'install --cask vercel', 'link --formula vercel'
        for channel, fail, expected in (
            ('1password', '', []),
            ('1password@beta', 'fetch', [fetch]),
            ('1password@beta', 'unlink', [fetch, unlink]),
            ('1password@beta', 'install', [fetch, unlink, install, restore]),
            ('1password@beta', '', [fetch, unlink, install]),
        ):
            with self.subTest(channel=channel, fail=fail), tempfile.TemporaryDirectory() as directory:
                home = Path(directory)
                link = home / 'var/homebrew/linked/vercel'
                link.parent.mkdir(parents=True)
                link.symlink_to(home / 'old')
                commands = home / 'commands'
                commands.touch()
                env = dict(HOME=directory, PATH=os.environ['PATH'], SELECTED=channel, FAIL_ON=fail)
                result = subprocess.run(['/bin/bash', '-c', script, 'test', str(ROOT)], env=env, capture_output=True, text=True)
                self.assertEqual(result.returncode == 0, channel == '1password@beta' and not fail, result.stdout + result.stderr)
                self.assertEqual(commands.read_text().splitlines(), expected)

    def test_profile_fragments_are_literal_private_and_scoped(self):
        script = '''
set -eu
DOTFILES_DIR="$1"
source "$1/scripts/lib/env.sh"
source "$1/scripts/lib/render.sh"
dot_apply_defaults
render_template_to_file "$1/system/$2.template" /dev/stdout
'''
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory) / '.config/dot'
            folder.mkdir(parents=True)
            def render(name, check=True):
                return subprocess.run(['/bin/bash', '-c', script, 'test', str(ROOT), name],
                                      env=dict(HOME=directory, PATH=os.environ['PATH']),
                                      text=True, capture_output=True, check=check)
            for template, filename in [('gitconfig', 'gitconfig.local'), ('1password.agent.toml', '1password-agent.local.toml')]:
                original = render(template).stdout
                self.assertNotIn('local-only', original)
                extra = folder / filename
                extra.write_text('# local-only __HOME__ $(false)\n')
                extra.chmod(0o600)
                self.assertEqual(render(template).stdout, original + extra.read_text())
                extra.chmod(0o644)
                self.assertNotEqual(render(template, False).returncode, 0)
                extra.unlink()
                extra.symlink_to(folder / 'missing')
                self.assertNotEqual(render(template, False).returncode, 0)
                extra.unlink()
                extra.write_text('# local-only\n')
                extra.chmod(0o600)

    def test_signing_rotation_retains_previous_trust_without_using_it_for_new_commits(self):
        script = '''
set -eu
DOTFILES_DIR="$1"
source "$DOTFILES_DIR/scripts/lib/env.sh"
source "$DOTFILES_DIR/scripts/lib/render.sh"
dot_apply_defaults
render_template_to_file "$DOTFILES_DIR/system/git-allowed-signers.template" /dev/stdout
render_template_to_file "$DOTFILES_DIR/system/gitconfig.template" /dev/stdout
'''
        old = 'test-signer ssh-ed25519 OLD_PUBLIC_KEY'
        env = dict(HOME='/var/empty', PATH=os.environ['PATH'], DOT_GIT_USER_EMAIL='test-signer', DOT_GIT_SIGNING_KEY='ssh-ed25519 NEW_PUBLIC_KEY', DOT_GIT_EXTRA_ALLOWED_SIGNERS=old)
        env.pop('DOT_GIT_ALLOWED_SIGNER_PRINCIPALS', None)
        result = subprocess.run(['/bin/bash', '-c', script, 'dot-test', str(ROOT)], env=env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('test-signer ssh-ed25519 NEW_PUBLIC_KEY\n' + old, result.stdout)
        self.assertIn('signingkey = ssh-ed25519 NEW_PUBLIC_KEY', result.stdout)
        self.assertNotIn('signingkey = ssh-ed25519 OLD_PUBLIC_KEY', result.stdout)

    def test_agent_setup_merges_cursor_independently_and_only_once(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            dest = home / '.cursor/cli-config.json'
            dest.parent.mkdir()
            local = {'authInfo': {'account': 'local-only'}, 'permissions': {'allow': ['example']}}
            original = json.dumps({**local, 'attribution': {'attributeCommitsToAgent': True, 'attributePRsToAgent': True}})
            dest.write_text(original)
            setup = home / 'setup.env'
            setup.write_text('DOT_ENABLE_CODEX_CONFIG=0\nDOT_SKILL_SOURCES=""\nDOT_PLUGIN_MODE=link\n')
            backups = home / 'backups'
            env = dict(os.environ, HOME=directory, DOT_BACKUP_DIR=str(backups),
                       CLAUDE_CONFIG_DIR=str(home / '.claude'), CODEX_HOME=str(home / '.codex'),
                       DOT_SKILL_ROOTS_STATE=str(home / 'skill-roots'))
            command = ['/bin/bash', str(ROOT / 'scripts/plugins.sh'), '--env-file', str(setup)]

            def run(*options):
                result = subprocess.run([*command, *options], env=env, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertNotIn('local-only', result.stdout + result.stderr)
                return result.stdout

            self.assertIn('Cursor CLI config', run('--dry-run'))
            self.assertEqual(dest.read_text(), original)
            self.assertFalse(backups.exists())
            run()
            self.assertEqual(json.loads(dest.read_text()), {
                **local, 'attribution': {'attributeCommitsToAgent': False, 'attributePRsToAgent': False},
            })
            self.assertFalse((home / '.codex/config.toml').exists())
            self.assertFalse((home / '.cursor/skills').exists())
            backup = backups / str(dest).lstrip('/')
            self.assertEqual(backup.read_text(), original)
            self.assertEqual(backup.stat().st_mode & 0o777, 0o600)
            self.assertEqual(dest.stat().st_mode & 0o777, 0o600)
            modified = dest.stat().st_mtime_ns
            self.assertIn('Cursor CLI config already current', run())
            self.assertEqual(dest.stat().st_mtime_ns, modified)
            self.assertEqual(backup.read_text(), original)

    def test_setup_retires_only_managed_links_and_preserves_shared_configs(self):
        with tempfile.TemporaryDirectory() as directory:
            home = Path(directory)
            config = home / '.config'
            legacy = config / 'neofetch/config.conf'
            legacy.parent.mkdir(parents=True)
            legacy.symlink_to(ROOT / 'terminal/neofetch')
            retired = home / '.local/bin/let'
            retired.parent.mkdir(parents=True)
            retired.symlink_to(ROOT / 'terminal/bin/let')
            shared = config / 'biome/biome.json'
            shared.parent.mkdir()
            shared.symlink_to(ROOT / 'biome.json')
            rex = config / 'rex/init.lua'
            rex.parent.mkdir()
            rex.write_text('-- original')
            setup = home / 'setup.env'
            setup.write_text('DOT_DEFAULT_SHELL=none\nDOT_ENABLE_DIA=0\nDOT_ENABLE_SYSTEM_EXTENSIONS=0\n')
            env = dict(HOME=directory, PATH=os.environ['PATH'], TMPDIR=directory, PYTHONDONTWRITEBYTECODE='1',
                       ELEVENLABS_API_KEY='terminal-only')

            def run(*options):
                command = ['/bin/bash', str(ROOT / 'scripts/setup.sh'), '--no-brew', '--env-file', str(setup), *options]
                result = subprocess.run(command, env=env, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                return result.stdout

            self.assertIn(f'rm {legacy}', run('--dry-run'))
            self.assertTrue(legacy.is_symlink())
            self.assertEqual(rex.read_text(), '-- original')
            run()
            self.assertFalse(legacy.is_symlink())
            self.assertFalse(retired.is_symlink())
            for name in ('cho', 'fin', 'tao'):
                self.assertTrue((home / '.local/bin' / name).samefile(ROOT / 'terminal/bin' / name))
            self.assertFalse(legacy.parent.exists())
            self.assertEqual((home / '.bunfig.toml').readlink(), ROOT / 'bunfig.toml')
            self.assertEqual((config / 'typescript/tsconfig.json').readlink(), ROOT / 'tsconfig.json')
            self.assertTrue(shared.samefile(ROOT / 'biome.json'))
            self.assertTrue(rex.samefile(ROOT / 'terminal/rex/init.lua'))
            profiles = [config / 'dot/env.zsh', config / 'dot/env.fish']
            for profile in profiles:
                self.assertNotIn('ELEVENLABS_API_KEY', profile.read_text())
                self.assertNotIn('LET_HOME', profile.read_text())
                self.assertIn('homebrew/Brewfile.primary:homebrew/Brewfile.personal', profile.read_text())
            backups = list((home / '.dotfiles-backups').glob('*/' + str(rex).lstrip('/')))
            self.assertEqual([b.read_text() for b in backups], ['-- original'])

            legacy.parent.mkdir()
            legacy.symlink_to(home / 'unrelated.json')
            with setup.open('a') as stream:
                stream.write('ELEVENLABS_API_KEY="profile-only"\n')
            self.assertNotIn('profile-only', run())
            for profile in profiles:
                self.assertIn('profile-only', profile.read_text())
                self.assertEqual(profile.stat().st_mode & 0o777, 0o600)
            self.assertEqual(legacy.readlink(), home / 'unrelated.json')
            legacy.unlink()
            legacy.write_text('local settings')
            setup.write_text(setup.read_text().split('ELEVENLABS_API_KEY')[0])
            run()
            for profile in profiles:
                self.assertNotIn('ELEVENLABS_API_KEY', profile.read_text())
            self.assertEqual(legacy.read_text(), 'local settings')

    def test_onepassword_channel_selects_one_package(self):
        for channel, package in ((None, '1password'), ('beta', '1password@beta'), ('nightly', '1password@nightly')):
            with self.subTest(channel=channel):
                env = dict(os.environ)
                env.pop('HOMEBREW_BUNDLE_ONEPASSWORD_CHANNEL', None)
                if channel is not None:
                    env['HOMEBREW_BUNDLE_ONEPASSWORD_CHANNEL'] = channel
                result = subprocess.run(['brew', 'bundle', 'list', '--cask', '--file', str(ROOT / 'homebrew/Brewfile.primary')], env=env, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                packages = [line for line in result.stdout.splitlines() if line in ('1password', '1password@beta', '1password@nightly')]
                self.assertEqual(packages, [package])

    def test_onepassword_channel_survives_generated_shell_env(self):
        script = '''
set -eu
DOTFILES_DIR="$1"
for lib in env render shell; do source "$DOTFILES_DIR/scripts/lib/$lib.sh"; done
dot_apply_defaults
shell_env_content "$2" /tmp/dot-channel-check
'''
        for shell in ('zsh', 'fish'):
            with self.subTest(shell=shell):
                env = dict(os.environ, DOT_ONEPASSWORD_CHANNEL='beta')
                result = subprocess.run(['/bin/bash', '-c', script, 'dot-test', str(ROOT), shell], env=env, capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                for name in ('DOT_ONEPASSWORD_CHANNEL', 'HOMEBREW_BUNDLE_ONEPASSWORD_CHANNEL'):
                    match = re.search(r"(?:export |set -gx )" + name + r"[= ]'([^']+)'", result.stdout)
                    self.assertIsNotNone(match)
                    self.assertEqual(match.group(1), 'beta')


if __name__ == '__main__':
    unittest.main()
