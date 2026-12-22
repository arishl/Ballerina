import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from ballerina_artifacts import inspect_artifact
from ballerina_benchmarks import compare_files


class EvidenceTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which('clang++') and (shutil.which('llvm-objdump') or sys.platform == 'darwin'), 'requires LLVM tools')
    def test_overloads_and_missing_lines(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / 'sample.cpp'
            src.write_text('int filter(int v) { return v+1; }\ndouble filter(double v) { return v+1; }\n')
            artifact = Path(tmp) / 'sample.o'
            for debug in (True, False):
                subprocess.run(['clang++', '-O2', '-g' if debug else '-g0', '-c', src, '-o', artifact], check=True)
                choices = inspect_artifact(artifact, 'filter')['matches']
                self.assertEqual({s['name'] for s in choices}, {'filter(int)', 'filter(double)'})
                result = inspect_artifact(artifact, 'filter', choices[0]['id'])
                self.assertEqual(result['source_locations'], 'available' if debug else 'unavailable')
                self.assertTrue(bytes.fromhex(result['instructions'][0]['bytes']))
                self.assertEqual(inspect_artifact(artifact, 'not_emitted')['count'], 0)
            main = Path(tmp) / 'main.cpp'
            main.write_text('int filter(int); int main() { return filter(0); }')
            binary = Path(tmp) / 'app'
            subprocess.run(['clang++', main, artifact, '-o', binary], check=True)
            linked = inspect_artifact(binary, 'filter(int)')
            self.assertEqual(linked['count'], 1)
            self.assertEqual(linked['source_locations'], 'unavailable')

    def test_benchmark_units_and_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = (Path(tmp) / name for name in ('before.json', 'after.json'))
            data = {'context': {'workload_id': 'sample'}, 'benchmarks': [
                {'name': 'sum/32', 'real_time': n, 'time_unit': 'us'} for n in (1, 2, 3)]}
            a.write_text(json.dumps(data))
            data['benchmarks'] = [{'name': 'sum/32', 'real_time': 1000, 'time_unit': 'ns'}]
            b.write_text(json.dumps(data))
            row = compare_files(a, b)['benchmarks'][0]
            self.assertEqual(row['before'], {'samples': 3, 'median_ns': 2000, 'min_ns': 1000, 'max_ns': 3000})
            self.assertEqual(row['wall_time_change_percent'], -50)
            data['context']['workload_id'] = 'other'
            b.write_text(json.dumps(data))
            report = compare_files(a, b)
            self.assertTrue(report['warnings'])
            self.assertNotIn('wall_time_change_percent', report['benchmarks'][0])
