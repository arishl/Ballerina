"""Compare recorded wall times from Google Benchmark JSON. Never run benchmark code."""

import json
import math
import statistics
from pathlib import Path

UNITS = {'ns': 1, 'us': 1000, 'ms': 1000000, 's': 1000000000}


def load(path):
    data = json.loads(Path(path).read_text())
    if not isinstance(data, dict) or not isinstance(data.get('benchmarks'), list) or not isinstance(data.get('context'), dict):
        raise ValueError('Expected Google Benchmark JSON with context and benchmarks.')
    samples = {}
    for row in data['benchmarks']:
        if not isinstance(row, dict) or not isinstance(row.get('name'), str):
            raise ValueError('Expected a benchmark row with a name.')
        if row.get('run_type', 'iteration') != 'iteration':
            continue
        if row.get('error_occurred') or row.get('skipped') not in (None, False, '', 'not_skipped'):
            raise ValueError(f"Incomplete benchmark: {row.get('name')}")
        time = row['real_time']
        if row['time_unit'] not in UNITS or not isinstance(time, (int, float)) or not math.isfinite(time) or time < 0:
            raise ValueError('Invalid benchmark wall time or unit.')
        samples.setdefault(row['name'], []).append(time * UNITS[row['time_unit']])
    if not samples:
        raise ValueError('No raw samples. Export individual repetitions, not just aggregates.')
    return data['context'], samples


def summary(values):
    return {'samples': len(values), 'median_ns': statistics.median(values),
            'min_ns': min(values), 'max_ns': max(values)}


def compare_files(before, after):
    a, old = load(before)
    b, new = load(after)
    # Dates and load averages naturally change between repeated runs.
    changed = sorted(k for k in set(a) | set(b) if k not in {'date', 'load_avg', 'executable'} and a.get(k) != b.get(k))
    warnings = [f'Context differs: {k}' for k in changed]
    if not a.get('workload_id') or not b.get('workload_id'):
        warnings.append('Missing workload_id. Input equivalence is unknown.')
    rows = []
    for name in sorted(set(old) | set(new)):
        left = summary(old[name]) if name in old else None
        right = summary(new[name]) if name in new else None
        row = {'name': name, 'before': left, 'after': right}
        if left is None or right is None:
            row['warning'] = 'No matching benchmark name in the other report.'
        elif not warnings and left['median_ns'] > 0:
            row['wall_time_change_percent'] = 100 * (right['median_ns'] / left['median_ns'] - 1)
        rows.append(row)
    return {'metric': 'real_time', 'unit': 'ns', 'before_workload': a.get('workload_id'),
            'after_workload': b.get('workload_id'), 'warnings': warnings, 'benchmarks': rows}
