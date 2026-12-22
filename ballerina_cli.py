#!/usr/bin/env python3
"""Inspect what Clang generates for a C or C++ source file."""

import argparse
import difflib
import json
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

LEVELS = ('0', '1', '2', '3', 's', 'z', 'g', 'fast')
VALUE_FLAGS = {'-I', '-D', '-U', '-F', '-isystem', '-iquote', '-isysroot',
               '--sysroot', '-include', '-target', '--target', '-arch', '-x'}
SIMPLE_FLAGS = {'-g', '-fPIC', '-fpic', '-fPIE', '-fpie', '-pthread', '-fopenmp',
                '-ffast-math', '-fno-exceptions', '-fno-rtti', '-DNDEBUG'}


def load_entries(database):
    path = Path(database).resolve()
    if path.is_dir():
        path /= 'compile_commands.json'
    entries = json.loads(path.read_text())
    if not isinstance(entries, list) or not entries:
        raise ValueError('expected a nonempty compilation database')
    for e in entries:
        if not isinstance(e, dict) or not all(isinstance(e.get(k), str) for k in ('file', 'directory')):
            raise ValueError('invalid compilation database entry')
        if not Path(e['directory']).is_absolute():
            raise ValueError('expected an absolute build directory')
        if not isinstance(e.get('command'), str) and not isinstance(e.get('arguments'), list):
            raise ValueError('expected command or arguments in compilation database')
    return entries


def entry_args(entry):
    args = entry['arguments'] if 'arguments' in entry else shlex.split(entry['command'])
    if not isinstance(args, list) or not args or not all(isinstance(arg, str) for arg in args):
        raise ValueError('expected a nonempty compiler argument list')
    if not re.fullmatch(r'(?:clang(?:\+\+)?(?:-\d+)?|cc|c\+\+)', Path(args[0]).name):
        raise ValueError('expected a direct Clang command without a compiler wrapper')
    return args


def build_command(source, database, entry_index=None):
    if not database:
        if entry_index is not None:
            raise ValueError('--entry requires a compilation database')
        driver = 'clang' if source.suffix == '.c' else 'clang++'
        return Path.cwd(), [driver, str(source)]
    matches = [e for e in load_entries(database) if (Path(e['directory']) / e['file']).resolve() == source]
    if not matches:
        raise ValueError(f'no build entry for {source}')
    if entry_index is None and len(matches) != 1:
        choices = '\n'.join(f'{i}: {e.get("output") or e.get("command") or e.get("arguments")}'
                            for i, e in enumerate(matches, 1))
        raise ValueError(f'multiple build entries; select --entry NUMBER (MCP: entry):\n{choices}')
    if entry_index is not None and not 1 <= entry_index <= len(matches):
        raise ValueError(f'entry must be between 1 and {len(matches)}')
    entry = matches[(entry_index or 1) - 1]
    cwd = Path(entry['directory'])
    args = entry_args(entry)
    command = [args[0]]
    # Replay frontend settings, not object files, dependency files, or plugins.
    it = iter(args[1:])
    for arg in it:
        if arg in VALUE_FLAGS | {'-o', '-MT', '-MQ', '-MF'}:
            value = next(it, None)
            if value is None:
                raise ValueError(f'missing argument after {arg}')
            if arg in VALUE_FLAGS:
                command.extend((arg, value))
        elif arg in {'-c', '-MD', '-MMD', '-MP'}:
            continue
        elif (arg in SIMPLE_FLAGS or re.fullmatch(r'-O(?:[0-3sgz]|fast)?', arg)
              or arg.startswith(('-I', '-D', '-U', '-F', '-std=', '-stdlib=', '-march=',
                                 '-mcpu=', '--sysroot=', '--target=', '-mmacosx-version-min='))):
            command.append(arg)
        elif not arg.startswith(('-', '@')) and (cwd / arg).resolve() == source:
            continue
        else:
            raise ValueError(f'unsupported build argument: {arg} (not silently omitted)')
    return cwd, command + [str(source)]


def run(command, cwd):
    result = subprocess.run(command, cwd=cwd, capture_output=True, text=True, errors='replace', timeout=30)
    if result.returncode:
        raise ValueError(result.stderr.strip() or f'{command[0]} exited with {result.returncode}')
    return result


def capture(base, cwd, emit, level, pass_filter='.*'):
    command = list(base)
    if level is not None:
        command.append('-O' + level)
    command += ['-S', '-o', '-', '-fno-color-diagnostics']
    if emit == 'ir':
        command.append('-emit-llvm')
    elif emit == 'remarks':
        command += [f'-{kind}={pass_filter}' for kind in ('Rpass', 'Rpass-missed', 'Rpass-analysis')]
    result = run(command, cwd)
    return {'command': command, 'output': '' if emit == 'remarks' else result.stdout,
            'diagnostics': result.stderr}


def doctor(workspace, database):
    root = Path(workspace).resolve(strict=True)
    if not root.is_dir():
        raise ValueError('workspace must be a directory')
    entries = load_entries(root / database) if database else []
    names = set()
    for entry in entries:
        directory = Path(entry['directory'])
        if not directory.is_dir():
            raise ValueError(f'build directory does not exist: {directory}')
        driver = entry_args(entry)[0]
        names.add(str((directory / driver).resolve()) if '/' in driver else driver)
    drivers = {}
    for name in sorted(names or {'clang', 'clang++'}):
        version = run([name, '--version'], root).stdout.strip()
        if 'clang' not in version.lower():
            raise ValueError(f'{name} is not Clang')
        drivers[name] = version.splitlines()[0]
    return {'workspace': str(root), 'compilers': drivers, 'database_entries': len(entries),
            'mode': 'compilation database' if database else 'standalone'}


def function_ir(text, symbol):
    # A definition starts at column zero. Declarations and call sites do not match.
    name = re.escape(symbol)
    match = re.search(r'^define [^\n]*?@(?:' + name + '|"' + name + r'")\([^\n]*\{\n.*?^\}',
                      text, re.M | re.S)
    if not match:
        raise ValueError(f'no IR definition for {symbol!r}; use the exact LLVM symbol (without @)')
    return match[0] + '\n'


def line_remarks(text, source, cwd, line):
    items = []
    rows = text.splitlines()
    for i, row in enumerate(rows):
        match = re.fullmatch(r'(.+):(\d+):(\d+): remark: (.*)', row)
        if match and int(match[2]) == line and (cwd / match[1]).resolve() == source:
            message = match[4]
            # Some passes put the explanation on the next line, before the caret display.
            while not message.rstrip().endswith(']') and i + 1 < len(rows):
                i += 1
                if re.match(r'^\s*\d*\s*\||^.*:\d+:\d+: ', rows[i]):
                    break
                message += '\n' + rows[i]
            items.append({'file': str(source), 'line': line, 'column': int(match[3]), 'message': message.strip()})
    return items


def diff_reports(old, new):
    for report in (old, new):
        if not (isinstance(report, dict) and report.get('action') == 'inspect' and report.get('emit') == 'ir'
                and report.get('symbol') and isinstance(report.get('output'), str)):
            raise ValueError('expected an inspect --emit ir --symbol report')
    keys = ('source', 'symbol', 'compiler', 'compiler_path', 'directory', 'command')
    changed = [key for key in keys if old.get(key) != new.get(key)]
    diff = ''.join(difflib.unified_diff(old['output'].splitlines(True), new['output'].splitlines(True),
                                        'baseline', 'current'))
    return {'diff': diff, 'changed_settings': changed,
            'warning': 'Build settings differ: ' + ', '.join(changed) if changed else None}


def cli():
    parser = argparse.ArgumentParser(description=__doc__, epilog='Try: ./ballerina inspect examples/sum.c --opt 2')
    subs = parser.add_subparsers(dest='action', required=True)
    artifact = subs.add_parser('artifact', help='find and disassemble a function in an existing object or binary')
    artifact.add_argument('path', type=Path)
    artifact.add_argument('query', help='function name or demangled signature')
    artifact.add_argument('--selection', help='symbol ID from an ambiguous result')
    benchmarks = subs.add_parser('benchmarks', help='compare two Google Benchmark JSON files')
    benchmarks.add_argument('before', type=Path)
    benchmarks.add_argument('after', type=Path)
    health = subs.add_parser('doctor', help='check the workspace, compiler, and database')
    health.add_argument('--workspace', default='.')
    health.add_argument('-p', '--database')
    snapshots = subs.add_parser('diff-reports', help='compare two saved function IR reports')
    snapshots.add_argument('baseline', type=Path)
    snapshots.add_argument('current', type=Path)
    for name, help_text in [('inspect', 'show compiler output'), ('compare', 'diff two optimization levels')]:
        sub = subs.add_parser(name, help=help_text)
        sub.add_argument('source', type=Path, help='path to a C or C++ source file')
        sub.add_argument('-p', '--database', help='compilation database file or build directory')
        sub.add_argument('--entry', type=int, help='select a build entry (number starts at 1)')
        sub.add_argument('--emit', choices=('asm', 'ir', 'remarks') if name == 'inspect' else ('asm', 'ir'), default='asm',
                         help='output format (default: asm for assembly code)')
        sub.add_argument('--json', action='store_true', help='include commands, output, and diagnostics as JSON')
        if name == 'inspect':
            sub.add_argument('--line', type=int, help='select remarks at this source line')
            sub.add_argument('--symbol', help='select one exact LLVM IR function name')
            sub.add_argument('--opt', choices=LEVELS, help='override the build optimization level')
            sub.add_argument('--pass-filter', metavar='REGEX', help='limit remarks to matching Clang passes')
        else:
            sub.add_argument('--before', choices=LEVELS, default='0', help='first optimization level (default: 0)')
            sub.add_argument('--after', choices=LEVELS, default='2', help='second optimization level (default: 2)')
    args = parser.parse_args()
    if args.action == 'artifact':
        from ballerina_artifacts import inspect_artifact
        print(json.dumps(inspect_artifact(args.path, args.query, args.selection), indent=2))
        return
    if args.action == 'benchmarks':
        from ballerina_benchmarks import compare_files
        print(json.dumps(compare_files(args.before, args.after), indent=2))
        return
    if args.action == 'doctor':
        print(json.dumps(doctor(args.workspace, args.database), indent=2))
        return
    if args.action == 'diff-reports':
        print(json.dumps(diff_reports(json.loads(args.baseline.read_text()), json.loads(args.current.read_text())), indent=2))
        return
    if getattr(args, 'line', None) is not None and (args.line < 1 or args.emit != 'remarks'):
        parser.error('--line requires a positive source line and --emit remarks')
    if getattr(args, 'symbol', None) and args.emit != 'ir':
        parser.error('--symbol requires --emit ir')
    if getattr(args, 'pass_filter', None) is not None and args.emit != 'remarks':
        parser.error('--pass-filter requires --emit remarks')
    source = args.source.resolve(strict=True)
    cwd, base = build_command(source, args.database, args.entry)
    version = run([base[0], '--version'], cwd).stdout.strip()
    if 'clang' not in version.lower():
        raise ValueError('the selected compiler is not Clang')
    report = {'schema_version': 1, 'action': args.action, 'source': str(source),
              'directory': str(cwd), 'compiler': version, 'emit': args.emit,
              'compiler_path': shutil.which(base[0]) if '/' not in base[0] else str((cwd / base[0]).resolve())}
    if args.action == 'inspect':
        result = capture(base, cwd, args.emit, args.opt, args.pass_filter or '.*')
        report['optimization'] = next((opt for opt in reversed(result['command']) if opt.startswith('-O')), 'compiler default')
        if args.symbol:
            result['output'] = function_ir(result['output'], args.symbol)
            report['symbol'] = args.symbol
        if args.line is not None:
            items = line_remarks(result['diagnostics'], source, cwd, args.line)
            report.update(line=args.line, remarks=items)
            result['diagnostics'] = ''.join(f"{r['file']}:{r['line']}:{r['column']}: remark: {r['message']}\n" for r in items)
            if not items:
                result['diagnostics'] = f'Clang reported no matching remark at {source}:{args.line}.\n'
        report.update(result)
        output = result['diagnostics'] if args.emit == 'remarks' else result['output']
        diagnostics = '' if args.emit == 'remarks' else result['diagnostics']
    else:
        a, b = [capture(base, cwd, args.emit, level) for level in (args.before, args.after)]
        output = ''.join(difflib.unified_diff(a['output'].splitlines(True), b['output'].splitlines(True),
                                              '-O' + args.before, '-O' + args.after))
        report.update(before=a, after=b, diff=output)
        diagnostics = a['diagnostics'] + b['diagnostics']
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        sys.stdout.write(output)
        sys.stderr.write(diagnostics)


def main():
    try:
        cli()
    except (ValueError, OSError, KeyError, TypeError, subprocess.TimeoutExpired) as exc:
        sys.exit(f'ballerina: {exc}')


if __name__ == '__main__':
    main()
