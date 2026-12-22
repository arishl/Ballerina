import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import ballerina_cli as core

ROOT = Path(__file__).resolve().parents[1]


class EvidenceTests(unittest.TestCase):
    def test_line_matches_file_and_line(self):
        cwd = Path.cwd()
        diagnostics = ('header.h:4:2: remark: not here\nfile.c:5:2: remark: not here\n'
                       'file.c:4:7: remark: unrolled [-Rpass=loop-unroll]\n')
        items = core.line_remarks(diagnostics, cwd / 'file.c', cwd, 4)
        self.assertEqual([item['message'] for item in items], ['unrolled [-Rpass=loop-unroll]'])
        self.assertEqual(core.line_remarks(diagnostics, cwd / 'file.c', cwd, 9), [])

    def test_changed_settings(self):
        old = dict(action='inspect', emit='ir', symbol='sum', command=['clang', '-O1'], output='')
        result = core.diff_reports(old, dict(old, command=['clang', '-O3']))
        self.assertEqual(result['changed_settings'], ['command'])
        self.assertIn('command', result['warning'])

    @unittest.skipUnless(shutil.which('cmake') and shutil.which('clang++') and shutil.which('make'), 'requires CMake, make, and Clang++')
    def test_real_database(self):
        project = ROOT / 'examples/cmake'
        with tempfile.TemporaryDirectory() as tmp:
            build = Path(tmp) / 'build'
            subprocess.run(['cmake', '-S', project, '-B', build, '-G', 'Unix Makefiles',
                            '-DCMAKE_CXX_COMPILER=clang++', '-DCMAKE_BUILD_TYPE=Release'], check=True, capture_output=True)
            subprocess.run(['cmake', '--build', build, '--parallel', '2'], check=True, capture_output=True)
            command = [ROOT / 'ballerina', 'inspect', project / 'filter.cpp', '-p', build, '--json']
            ambiguous = subprocess.run(command, capture_output=True, text=True)
            self.assertNotEqual(ambiguous.returncode, 0)
            self.assertIn('--entry', ambiguous.stderr)
            outputs = []
            for index in ('1', '2'):
                data = json.loads(subprocess.check_output(command + ['--entry', index, '--emit', 'ir', '--symbol', 'scale']))
                self.assertNotIn('@filter(', data['output'])
                outputs.append(data['output'])
            self.assertNotEqual(*outputs)
            line = json.loads(subprocess.check_output(command + ['--entry', '1', '--emit', 'remarks', '--line', '1']))
            self.assertEqual(line['remarks'], [])
            self.assertEqual(line['optimization'], '-O3')
            self.assertIn('no matching remark', line['diagnostics'])
