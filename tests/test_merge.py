"""Guard the one write path that can silently lose app-owned agent state."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import merge_agent_config as merge  # noqa: E402


class MergeTests(unittest.TestCase):
    def test_cursor_only_manages_attribution_even_if_the_template_grows(self):
        runtime = {
            'authInfo': {'signedIn': True},
            'model': {'id': 'local-choice'},
            'selectedModel': {'id': 'previous-choice'},
            'modelParameters': {'effort': 'high'},
            'modelSelectionHistory': [{'name': 'previous-choice'}],
            'permissions': {'allow': [], 'deny': ['example']},
            'privacyCache': {'enabled': True},
            'env': {'DISABLE_AUTO_COMPACT': '1'},  # Claude's retirements never apply here.
            'future': [1, None, False],
        }
        live = {**runtime, 'attribution': {'attributeCommitsToAgent': True, 'other': 'local'}}
        managed = json.loads((ROOT / 'agents/cursor.json').read_text())
        managed.update({key: {} for key in runtime})
        managed['extra'] = 'ignored'
        managed['attribution']['other'] = 'ignored'
        flags = {'attributeCommitsToAgent': False, 'attributePRsToAgent': False}
        result = merge.compose(live, managed, 'cursor')
        self.assertEqual(result, {**runtime, 'attribution': {**flags, 'other': 'local'}})
        self.assertEqual(merge.compose({}, managed, 'cursor'), {'attribution': flags})
        self.assertIs(live['attribution']['attributeCommitsToAgent'], True)

    def test_retirement_removes_old_values_and_keeps_local_overrides(self):
        codex = tomllib.loads((ROOT / 'agents/codex.toml').read_text())
        live = {
            'model': 'chosen', 'model_reasoning_effort': 'high', 'service_tier': 'priority',
            'model_context_window': 300000, 'model_auto_compact_token_limit': 270000,
            'model_verbosity': 'high', 'history': {'persistence': 'none'},
            'features': {'multi_agent': True, 'hooks': False},
            'shell_environment_policy': {'inherit': 'all'},
            'desktop': {'open-in-target-preferences': {'global': 'other'}},
        }
        result = merge.compose(live, codex, 'toml')
        for key in ('model', 'model_reasoning_effort', 'service_tier', 'model_verbosity'):
            self.assertEqual(result[key], live[key])
        self.assertNotIn('model_context_window', result)
        self.assertNotIn('model_auto_compact_token_limit', result)
        self.assertNotIn('multi_agent', result['features'])
        self.assertIs(result['features']['hooks'], False)
        self.assertNotIn('inherit', result['shell_environment_policy'])
        self.assertIs(result['shell_environment_policy']['ignore_default_excludes'], False)
        self.assertEqual(result['history']['persistence'], 'none')
        self.assertEqual(result['desktop']['open-in-target-preferences']['global'], 'other')
        self.assertEqual(merge.compose(result, codex, 'toml'), result)

        claude = json.loads((ROOT / 'agents/claude.json').read_text())
        live = {
            'model': 'chosen', 'theme': 'light', 'autoCompactEnabled': False,
            'env': {'DISABLE_AUTO_COMPACT': '1'}, 'alwaysThinkingEnabled': True,
            'sandbox': {'enabled': False, 'network': {'allowedDomains': []}},
            'statusLine': {'padding': 0}, 'teammateMode': 'in-process',
            'extraKnownMarketplaces': {'claude-plugins-official': {'autoUpdate': False}},
        }
        result = merge.compose(live, claude, 'json')
        for key in ('model', 'theme', 'autoCompactEnabled', 'extraKnownMarketplaces'):
            self.assertEqual(result[key], live[key])
        self.assertNotIn('DISABLE_AUTO_COMPACT', result['env'])
        self.assertNotIn('alwaysThinkingEnabled', result)
        self.assertNotIn('teammateMode', result)
        self.assertNotIn('padding', result['statusLine'])
        self.assertEqual(result['sandbox'], {'network': {'allowedDomains': []}})
        self.assertEqual(merge.compose(result, claude, 'json'), result)

    def test_sync_preserves_local_access_and_extends_claude_rules_once(self):
        settings = tomllib.loads((ROOT / 'agents/codex.toml').read_text())
        for mode in ('read-only', 'danger-full-access'):
            local = {'sandbox_mode': mode, 'approval_policy': 'untrusted', 'approvals_reviewer': 'user'}
            synced = merge.compose(local, settings, 'toml')
            self.assertEqual({key: synced[key] for key in local}, local)
        claude = json.loads((ROOT / 'agents/claude.json').read_text())
        local = {
            'permissions': {'defaultMode': 'plan', 'deny': ['Read(./private/**)'], 'ask': ['Bash(git push *)']},
            'autoMode': {'soft_deny': ['$defaults', 'Keep local'], 'hard_deny': ['Private rule']},
            'hooks': {'SessionStart': [{'hooks': []}]},
        }
        result = merge.compose(local, claude, 'json')
        self.assertEqual(result['permissions']['defaultMode'], 'plan')
        self.assertEqual(result['permissions']['ask'], local['permissions']['ask'])
        self.assertEqual(result['permissions']['deny'], claude['permissions']['deny'] + local['permissions']['deny'])
        self.assertEqual(result['autoMode']['soft_deny'], claude['autoMode']['soft_deny'] + ['Keep local'])
        self.assertEqual(result['autoMode']['hard_deny'], ['Private rule'])
        self.assertEqual(result['hooks'], local['hooks'])
        self.assertEqual(merge.compose(result, claude, 'json'), result)
        with self.assertRaises(ValueError):
            merge.compose({'permissions': {'deny': 'Read(./private/**)'}}, claude, 'json')

    def test_independent_status_line_is_not_replaced(self):
        managed = json.loads((ROOT / 'agents/claude.json').read_text())
        local = {'statusLine': {'type': 'command', 'command': 'custom-local-command'}}
        self.assertEqual(merge.compose(local, managed, 'json')['statusLine'], local['statusLine'])

    def test_only_retire_the_previous_managed_tool_path(self):
        tools = '/custom tools'
        codex = tomllib.loads(merge.render((ROOT / 'agents/codex.toml').read_text(), {'TOOLS_HOME': tools}))
        for path in (tools + '/let/let', '/local/custom-command'):
            with self.subTest(path=path):
                live = {'shell_environment_policy': {'set': {'LET': path}}}
                result = merge.compose(live, codex, 'toml', tools_home=tools)
                expected = {name.upper(): f'{tools}/{name}/{name}' for name in ('cho', 'fin', 'tao')}
                if path.startswith('/local/'):
                    expected['LET'] = path
                self.assertEqual(result['shell_environment_policy']['set'], expected)
                self.assertEqual(live['shell_environment_policy']['set'], {'LET': path})
                self.assertEqual(merge.compose(result, codex, 'toml', tools_home=tools), result)

    def test_merge_keeps_app_state_and_applies_template(self):
        live = {
            'model': 'in-app-choice',
            'approval_policy': 'on-request',
            'personality': 'pragmatic',
            'projects': {'/repo': {'trust_level': 'trusted'}},
            'plugins': {'kept@market': {'enabled': False}},
            'mcp_servers': {'paper': {'command': 'paper', 'args': ['mcp']}},
            'unknown': {'kept': True},
        }
        managed = {
            'model': 'template-model',
            'approval_policy': 'never',
            'plugins': {'kept@market': {'enabled': True}, 'new@market': {'enabled': True}},
            'mcp_servers': {'paper': {'url': 'http://127.0.0.1/mcp'}},
        }
        result = merge.compose(live, managed, 'toml')
        self.assertEqual(result['model'], 'in-app-choice')  # seed-only
        self.assertEqual(result['approval_policy'], 'on-request')  # retain local policy
        self.assertNotIn('personality', result)  # retired
        self.assertEqual(result['projects'], live['projects'])  # app-owned
        self.assertEqual(result['plugins'], {'kept@market': {'enabled': False}, 'new@market': {'enabled': True}})
        self.assertEqual(result['mcp_servers'], live['mcp_servers'])  # never field-merged
        self.assertEqual(result['unknown'], {'kept': True})
        self.assertEqual(live['personality'], 'pragmatic')  # input not mutated
        self.assertEqual(tomllib.loads(merge.toml_dump(result)), result)

    def test_unparseable_live_config_is_never_replaced(self):
        with tempfile.TemporaryDirectory() as home:
            env = dict(os.environ, HOME=home)
            for name in ('CODEX_CONFIG_DEST', 'DOT_BACKUP_DIR', 'DOT_BACKUP_MANIFEST'):
                env.pop(name, None)
            for script, relative in (('claude.sh', '.claude/settings.json'), ('codex.sh', '.codex/config.toml'), ('cursor.sh', '.cursor/cli-config.json')):
                dest = Path(home) / relative
                dest.parent.mkdir(parents=True)
                dest.write_text('not valid [{')
                result = subprocess.run(['/bin/bash', str(ROOT / 'scripts' / script)], env=env, capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0, script)
                self.assertIn('could not be merged', result.stdout, script)
                self.assertEqual(dest.read_text(), 'not valid [{', script)

    def test_cursor_rejects_ambiguous_json_without_writing_or_logging_state(self):
        with tempfile.TemporaryDirectory() as directory:
            dest = Path(directory) / 'cli-config.json'
            for original in ('{"authInfo":"local-only","authInfo":{}}', '{"attribution":"local-only"}', '[]'):
                dest.write_text(original)
                result = subprocess.run(['/bin/bash', str(ROOT / 'scripts/cursor.sh'), f'--dest={dest}'],
                                        env=dict(os.environ, HOME=directory), capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertNotIn('local-only', result.stdout + result.stderr)
                self.assertEqual(dest.read_text(), original)
                self.assertFalse(list(dest.parent.glob('.dot-agent-config.*')))

    def test_unchanged_symlink_becomes_local_without_changing_source(self):
        with tempfile.TemporaryDirectory() as directory:
            fixture = Path(directory)
            env = dict(os.environ, DOT_BACKUP_DIR=str(fixture / 'backups'), DOT_BACKUP_MANIFEST=str(fixture / 'backups' / 'manifest.tsv'))
            for script, suffix in (('claude.sh', 'json'), ('codex.sh', 'toml'), ('cursor.sh', 'cursor.json')):
                with self.subTest(script=script):
                    dest = fixture / f'live.{suffix}'
                    command = ['/bin/bash', str(ROOT / 'scripts' / script), '--dest', str(dest)]
                    initial = subprocess.run(command, env=env, capture_output=True, text=True)
                    self.assertEqual(initial.returncode, 0, initial.stdout + initial.stderr)
                    source = fixture / f'source.{suffix}'
                    dest.rename(source)
                    original = source.read_bytes()
                    dest.symlink_to(source)

                    applied = subprocess.run(command, env=env, capture_output=True, text=True)
                    self.assertEqual(applied.returncode, 0, applied.stdout + applied.stderr)
                    self.assertFalse(dest.is_symlink())
                    self.assertEqual(dest.read_bytes(), original)
                    self.assertEqual(source.read_bytes(), original)
                    backup = fixture / 'backups' / str(dest).lstrip('/')
                    self.assertEqual(backup.read_bytes(), original)

                    unchanged = dest.stat().st_mtime_ns
                    repeated = subprocess.run(command, env=env, capture_output=True, text=True)
                    self.assertEqual(repeated.returncode, 0, repeated.stdout + repeated.stderr)
                    self.assertEqual(dest.stat().st_mtime_ns, unchanged)


if __name__ == '__main__':
    unittest.main()
