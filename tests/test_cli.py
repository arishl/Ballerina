import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which('clang'), 'requires Clang')
class CompilerTests(unittest.TestCase):
    def cli(self, *args, check=True):
        return subprocess.run([ROOT / 'ballerina', *args], text=True, capture_output=True, check=check)

    def test_compare(self):
        data = json.loads(self.cli('compare', ROOT / 'examples/sum.c', '--emit', 'ir', '--json').stdout)
        self.assertEqual((data['schema_version'], data['action']), (1, 'compare'))
        self.assertIn('define ', data['before']['output'])
        self.assertIn('--- -O0', data['diff'])

    def test_filtered_remarks(self):
        data = json.loads(self.cli('inspect', ROOT / 'examples/sum.c', '--opt', '2', '--emit',
                                   'remarks', '--pass-filter', 'no-such-pass', '--json').stdout)
        self.assertEqual((data['schema_version'], data['action']), (1, 'inspect'))
        self.assertIn('-Rpass=no-such-pass', data['command'])
        self.assertNotIn('remark:', data['diagnostics'])

    def test_filter_requires_remarks(self):
        result = self.cli('inspect', ROOT / 'examples/sum.c', '--pass-filter', 'inline', check=False)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, '')
        self.assertIn('--pass-filter requires --emit remarks', result.stderr)

    def test_project_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            source = directory / 'my file.c'
            source.write_text('int answer(void) { return ANSWER; }')
            entry = {'directory': tmp, 'file': source.name, 'command':
                     "clang -DANSWER=42 -O2 -MD -MF old.d -o old.o -c 'my file.c'"}
            db = directory / 'compile_commands.json'
            db.write_text(json.dumps([entry]))
            data = json.loads(self.cli('inspect', source, '-p', directory, '--emit', 'ir', '--json').stdout)
            self.assertIn('ret i32 42', data['output'])
            self.assertFalse((directory / 'old.d').exists())
            self.assertFalse((directory / 'old.o').exists())
            entry['command'] += ' -unsupported'
            db.write_text(json.dumps([entry]))
            result = self.cli('inspect', source, '-p', directory, check=False)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('unsupported build argument', result.stderr)
