"""Check the shared Bun defaults and Markdown editor filter in an isolated directory."""
import json
import os
import shutil
import tomllib
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ToolingTests(unittest.TestCase):
    def test_shared_defaults_match_templates_and_installed_schema(self):
        template = ROOT / 'agents/skills/align/references/templates/bunfig.toml'
        self.assertEqual(template.read_bytes(), (ROOT / 'bunfig.toml').read_bytes())
        packages = json.loads((ROOT / 'package.json').read_text())['devDependencies']
        version = packages['@biomejs/biome']
        schema = json.loads((ROOT / 'biome.json').read_text())['$schema']
        self.assertEqual(schema, f'https://biomejs.dev/schemas/{version}/schema.json')

    def test_markdown_filter_handles_spaces_escaped_pipes_and_fences(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            (work / 'package.json').write_text(json.dumps({'scripts': {'fmt': 'touch unexpected'}}))
            command = [str(ROOT / 'terminal/bin/dot-markdown'), str(work / 'two words.md')]
            source = '| Name | Value |\n| --- | --- |\n| α | a \\| b |\n\n~~~text\n| a  | b     |\n~~~\n'
            def run(text):
                return subprocess.run(command, input=text, cwd=work, text=True,
                                      capture_output=True, check=True).stdout
            result = run(source)
            self.assertIn('| α | a \\| b |', result)
            self.assertIn('| a  | b     |', result)
            self.assertEqual(run(result), result)
            self.assertFalse((work / 'unexpected').exists())

    def test_shared_oxc_and_bun_rules_stay_aligned(self):
        with (ROOT / 'bunfig.toml').open('rb') as source:
            bun = tomllib.load(source)
        fmt = json.loads((ROOT / '.oxfmtrc.json').read_text())
        lint = json.loads((ROOT / '.oxlintrc.json').read_text())
        biome = json.loads((ROOT / 'biome.json').read_text())
        for key, value in bun['fmt'].items():
            if key not in ('flavor', 'ignorePatterns'):
                self.assertEqual(fmt[key], value, key)
        self.assertTrue(set(bun['fmt']['ignorePatterns']) <= set(fmt['ignorePatterns']))
        expected = {k.replace('bun:test/', 'jest/'): v for k, v in bun['lint']['rules'].items()}
        self.assertEqual(lint['rules'], expected)
        self.assertEqual(lint['categories'], bun['lint']['categories'])
        self.assertEqual(lint['options']['typeAware'], bun['lint']['typeAware'])
        self.assertEqual(lint['options']['denyWarnings'], bun['lint']['maxWarnings'] == 0)
        self.assertEqual(biome['formatter']['lineWidth'], fmt['printWidth'])
        self.assertEqual(biome['formatter']['indentWidth'], fmt['tabWidth'])
        self.assertEqual(biome['formatter']['indentStyle'] == 'tab', fmt['useTabs'])
        self.assertEqual(biome['javascript']['formatter']['quoteStyle'] == 'single', fmt['singleQuote'])

    def test_private_profile_and_custom_hook_guards(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            env = {'PATH': os.environ['PATH'], 'HOME': directory, 'GIT_CONFIG_NOSYSTEM': '1'}
            def git(*args):
                return subprocess.check_output(['git', *args], cwd=work, env=env, text=True).strip()
            git('init', '--quiet', '--template=')
            for folder in ('.githooks', 'scripts'):
                (work / folder).mkdir()
            for name in ('scripts/hooks.sh', '.githooks/pre-commit', '.githooks/commit-msg'):
                shutil.copy2(ROOT / name, work / name)
            git('config', '--local', 'core.hooksPath', 'custom')
            run = subprocess.run(['scripts/hooks.sh'], cwd=work, env=env, capture_output=True)
            self.assertNotEqual(run.returncode, 0)
            self.assertEqual(git('config', '--get', 'core.hooksPath'), 'custom')
            git('config', '--local', 'core.hooksPath', '.husky/_')
            subprocess.run(['scripts/hooks.sh'], cwd=work, env=env, check=True)
            self.assertEqual(git('config', '--get', 'core.hooksPath'), '.githooks')
            (work / 'setup.env').write_text('private')
            git('add', '-f', 'setup.env')
            (work / 'node_modules/.bin').mkdir(parents=True)
            (work / 'node_modules/.bin/biome').touch(mode=0o755)
            result = subprocess.run(['.githooks/pre-commit'], cwd=work, env=env, capture_output=True, text=True)
            self.assertIn('machine-only', result.stderr)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(git('show', ':setup.env'), 'private')
