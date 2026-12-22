import importlib.util
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(importlib.util.find_spec('mcp') and shutil.which('clang'), 'requires MCP SDK and Clang')
class ServerTests(unittest.IsolatedAsyncioTestCase):
    async def test_stdio(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        source = Path(tmp.name) / 'sum.c'
        source.write_text('int sum(void) { return 2; }')
        db = Path(tmp.name) / 'compile_commands.json'
        entry = dict(directory=tmp.name, file='sum.c', arguments=['clang', '-O1', '-c', 'sum.c'])
        db.write_text(json.dumps([entry]))
        params = StdioServerParameters(command=sys.executable, args=[
            str(ROOT / 'ballerina_mcp.py'), '--workspace', tmp.name, '-p', tmp.name])
        async with stdio_client(params) as streams, ClientSession(*streams) as session:
            await session.initialize()
            tools = await session.list_tools()
            self.assertEqual({tool.name for tool in tools.tools}, {'inspect', 'compare', 'doctor', 'save_baseline', 'compare_baseline', 'inspect_artifact', 'compare_benchmarks'})
            for name in ('inspect', 'compare'):
                result = await session.call_tool(name, {'source': 'sum.c', 'emit': 'ir'})
                self.assertFalse(result.isError, result.content)
                self.assertEqual(result.structuredContent['action'], name)
            saved = await session.call_tool('save_baseline', {'source': 'sum.c', 'symbol': 'sum'})
            self.assertFalse(saved.isError, saved.content)
            source.write_text('int sum(void) { return 3; }')
            changed = await session.call_tool('compare_baseline', {'baseline': saved.structuredContent['baseline']})
            self.assertIn('ret i32 3', changed.structuredContent['diff'])
            self.assertIsNone(changed.structuredContent['warning'])
            entry['arguments'][1] = '-O2'
            db.write_text(json.dumps([entry]))
            drift = await session.call_tool('compare_baseline', {'baseline': saved.structuredContent['baseline']})
            self.assertIn('command', drift.structuredContent['changed_settings'])
            health = await session.call_tool('doctor', {})
            self.assertEqual(health.structuredContent['database_entries'], 1)
            error = await session.call_tool('inspect', {'source': str(ROOT / 'ballerina')})
            self.assertTrue(error.isError)
            self.assertIn('workspace', error.content[0].text)
