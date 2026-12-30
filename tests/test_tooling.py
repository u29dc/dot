"""Check the shared Bun defaults and Markdown editor filter in an isolated directory."""
import json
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
