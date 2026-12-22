"""Serve Ballerina compiler reports over MCP stdio."""

import argparse
import json
import subprocess
import sys
from collections import OrderedDict
from uuid import uuid4

import ballerina_cli as core
from pathlib import Path
from typing import Any, Literal, Optional

from mcp.server.fastmcp import FastMCP

CLI = Path(core.__file__).resolve()
Level = Literal['0', '1', '2', '3', 's', 'z', 'g', 'fast']


def create_server(workspace: Path, database: Optional[Path]) -> FastMCP:
    server = FastMCP('Ballerina', instructions=(
        f'Inspect Clang output for C or C++ files in {workspace}. '
        'Use source paths relative to that directory. '
        'Compiler output is evidence about code generation, not a speed measurement.'
    ))

    def workspace_file(name: str) -> Path:
        path = (workspace / name).resolve(strict=True)
        if not path.is_relative_to(workspace) or not path.is_file():
            raise ValueError('Select a file inside the configured workspace.')
        return path

    @server.tool()
    def inspect_artifact(artifact: str, query: str, selection: Optional[str] = None) -> dict[str, Any]:
        """Find a function by C++ name in an existing ELF or Mach-O file. Choose an overload to see its bytes, addresses, and source lines. Does not run the file."""
        from ballerina_artifacts import inspect_artifact as inspect_file
        return inspect_file(workspace_file(artifact), query, selection)

    @server.tool()
    def compare_benchmarks(before: str, after: str) -> dict[str, Any]:
        """Compare recorded Google Benchmark JSON reports. Check workload warnings before interpreting median wall times."""
        from ballerina_benchmarks import compare_files
        return compare_files(workspace_file(before), workspace_file(after))

    def report(action: str, source: str, options: list[str]) -> dict[str, Any]:
        path = workspace_file(source)
        if path.suffix.lower() not in {'.c', '.cc', '.cpp', '.cxx', '.c++'}:
            raise ValueError('Select a C or C++ translation unit.')
        command = [sys.executable, str(CLI), action, '--json', *options]
        if database is not None:
            command += ['-p', str(database)]
        result = subprocess.run(command + ['--', str(path)], cwd=workspace,
                                capture_output=True, text=True, timeout=45)
        if result.returncode:
            raise ValueError(result.stderr.strip() or 'Compilation failed.')
        return json.loads(result.stdout)

    baselines = OrderedDict()

    @server.tool()
    def doctor() -> dict[str, Any]:
        """Check this server's workspace, Clang installation, and compilation database."""
        return core.doctor(workspace, database)

    @server.tool()
    def inspect(source: str, emit: Literal['asm', 'ir', 'remarks'] = 'asm',
                opt: Optional[Level] = None, pass_filter: Optional[str] = None,
                line: Optional[int] = None, symbol: Optional[str] = None,
                entry: Optional[int] = None) -> dict[str, Any]:
        """Show assembly, LLVM IR, or Clang remarks. Omit opt to keep the build setting. For remarks, select a source line or pass_filter. For IR, symbol selects one exact LLVM function name."""
        options = [f'--emit={emit}']
        if opt is not None:
            options.append(f'--opt={opt}')
        if pass_filter is not None:
            options.append(f'--pass-filter={pass_filter}')
        for flag, value in [('line', line), ('symbol', symbol), ('entry', entry)]:
            if value is not None:
                options.append(f'--{flag}={value}')
        return report('inspect', source, options)

    @server.tool()
    def compare(source: str, before: Level = '0', after: Level = '2',
                emit: Literal['asm', 'ir'] = 'asm', entry: Optional[int] = None,
                full: bool = False) -> dict[str, Any]:
        """Compare assembly or LLVM IR at two optimization levels. Read diff for changed lines."""
        options = [f'--before={before}', f'--after={after}', f'--emit={emit}']
        if entry is not None:
            options.append(f'--entry={entry}')
        data = report('compare', source, options)
        if not full:
            for side in ('before', 'after'):
                del data[side]['output']
        return data

    @server.tool()
    def save_baseline(source: str, symbol: str, opt: Optional[Level] = None,
                      entry: Optional[int] = None) -> dict[str, Any]:
        """Save one function's LLVM IR before editing. Use an exact LLVM symbol. The latest 16 baselines stay in memory until the server stops."""
        data = inspect(source, emit='ir', symbol=symbol, opt=opt, entry=entry)
        if not data.get('symbol'):
            raise ValueError('Select a nonempty LLVM symbol.')
        token = uuid4().hex
        baselines[token] = (source, symbol, opt, entry, data)
        if len(baselines) > 16:
            baselines.popitem(last=False)
        return {'baseline': token, 'symbol': symbol, 'command': data['command'], 'compiler': data['compiler']}

    @server.tool()
    def compare_baseline(baseline: str) -> dict[str, Any]:
        """Recompile the saved function after a source edit. Return its IR diff and report changed build settings."""
        if baseline not in baselines:
            raise ValueError('Unknown or expired baseline. Save a new baseline in this session.')
        source, symbol, opt, entry, old = baselines[baseline]
        current = inspect(source, emit='ir', symbol=symbol, opt=opt, entry=entry)
        return dict(core.diff_reports(old, current), baseline=baseline, symbol=symbol,
                    baseline_command=old['command'], current_command=current['command'])

    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', required=True, type=Path, help='trusted C or C++ project directory')
    parser.add_argument('-p', '--database', type=Path, help='trusted compilation database, relative to the workspace')
    args = parser.parse_args()
    root = args.workspace.resolve()
    if not root.is_dir():
        parser.error('--workspace must name an existing directory')
    db = (root / args.database).resolve() if args.database else None
    if db and not (db / 'compile_commands.json' if db.is_dir() else db).is_file():
        parser.error('compilation database not found')
    create_server(root, db).run(transport='stdio')


if __name__ == '__main__':
    main()
