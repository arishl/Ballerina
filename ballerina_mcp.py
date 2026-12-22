"""Serve Ballerina compiler reports over MCP stdio."""

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Literal, Optional

from mcp.server.fastmcp import FastMCP

CLI = Path(__file__).resolve().with_name('ballerina')
Level = Literal['0', '1', '2', '3', 's', 'z', 'g', 'fast']


def create_server(workspace: Path, database: Optional[Path]) -> FastMCP:
    server = FastMCP('Ballerina', instructions=(
        f'Inspect Clang output for C or C++ files in {workspace}. '
        'Use source paths relative to that directory. '
        'Compiler output is evidence about code generation, not a speed measurement.'
    ))

    def report(action: str, source: str, options: list[str]) -> dict[str, Any]:
        path = (workspace / source).resolve(strict=True)
        if not path.is_relative_to(workspace) or not path.is_file():
            raise ValueError('Select a source file inside the configured workspace.')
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

    @server.tool()
    def inspect(source: str, emit: Literal['asm', 'ir', 'remarks'] = 'asm',
                opt: Optional[Level] = None, pass_filter: Optional[str] = None) -> dict[str, Any]:
        """Show assembly, LLVM IR, or Clang remarks. Omit opt to keep the build setting. For remarks, pass_filter selects passes such as vectorize or inline."""
        options = [f'--emit={emit}']
        if opt is not None:
            options.append(f'--opt={opt}')
        if pass_filter is not None:
            options.append(f'--pass-filter={pass_filter}')
        return report('inspect', source, options)

    @server.tool()
    def compare(source: str, before: Level = '0', after: Level = '2',
                emit: Literal['asm', 'ir'] = 'asm') -> dict[str, Any]:
        """Compare assembly or LLVM IR at two optimization levels. Read diff for changed lines."""
        return report('compare', source, [f'--before={before}', f'--after={after}', f'--emit={emit}'])

    return server


if __name__ == '__main__':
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
