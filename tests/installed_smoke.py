"""Run against installed entry points from an isolated CMake workspace."""

import asyncio
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def check_codex(server, project, home):
    home.mkdir()
    env = dict(os.environ, CODEX_HOME=str(home))
    subprocess.run(['codex', 'mcp', 'add', 'ballerina', '--', server, '--workspace', project, '-p', 'build'],
                   env=env, cwd=project, check=True, timeout=30)
    proc = await asyncio.create_subprocess_exec('codex', 'app-server', env=env, cwd=project,
                                                stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE)

    async def send(method, params, request_id=None):
        msg = {'method': method, 'params': params}
        if request_id is not None:
            msg['id'] = request_id
        proc.stdin.write(json.dumps(msg).encode() + b'\n')
        await proc.stdin.drain()
        if request_id is not None:
            while True:
                line = await proc.stdout.readline()
                if not line:
                    raise RuntimeError('Codex closed stdout before replying')
                response = json.loads(line)
                if response.get('id') == request_id:
                    return response['result']

    try:
        await send('initialize', {'clientInfo': {'name': 'ballerina_test', 'version': '1'}}, 1)
        await send('initialized', {})
        result = await send('mcpServerStatus/list', {'serverName': 'ballerina'}, 2)
        assert any('inspect_artifact' in server['tools'] for server in result['data']), result
    finally:
        proc.stdin.close()
        if proc.returncode is None:
            proc.terminate()
        await proc.wait()


async def main():
    fixture = Path(__file__).resolve().parents[1] / 'examples/cmake'
    server = shutil.which('ballerina-mcp')
    assert server, 'installed entry point missing'
    with tempfile.TemporaryDirectory() as tmp:
        project = Path(tmp) / 'project'
        shutil.copytree(fixture, project)
        subprocess.run(['cmake', '-S', '.', '-B', 'build', '-G', 'Unix Makefiles', '-DCMAKE_CXX_COMPILER=clang++'],
                       cwd=project, check=True)
        params = StdioServerParameters(command=server, args=['--workspace', str(project), '-p', 'build'])
        async with stdio_client(params) as streams, ClientSession(*streams) as session:
            await session.initialize()
            result = await session.call_tool('inspect', {'source': 'filter.cpp', 'entry': 1, 'emit': 'ir', 'symbol': 'scale'})
            assert not result.isError and '@scale(' in result.structuredContent['output'], result
        await asyncio.wait_for(check_codex(server, project, Path(tmp) / 'codex'), timeout=60)


if __name__ == '__main__':
    asyncio.run(main())
