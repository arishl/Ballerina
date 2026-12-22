import importlib.util
import shutil
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(importlib.util.find_spec('mcp') and shutil.which('clang'), 'requires MCP SDK and Clang')
class ServerTests(unittest.IsolatedAsyncioTestCase):
    async def test_stdio(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        params = StdioServerParameters(command=sys.executable, args=[
            str(ROOT / 'ballerina_mcp.py'), '--workspace', str(ROOT / 'examples')])
        async with stdio_client(params) as streams, ClientSession(*streams) as session:
            await session.initialize()
            tools = await session.list_tools()
            self.assertEqual({tool.name for tool in tools.tools}, {'inspect', 'compare'})
            for name in ('inspect', 'compare'):
                result = await session.call_tool(name, {'source': 'sum.c', 'emit': 'ir'})
                self.assertFalse(result.isError, result.content)
                self.assertEqual(result.structuredContent['action'], name)
            error = await session.call_tool('inspect', {'source': '../ballerina'})
            self.assertTrue(error.isError)
            self.assertIn('workspace', error.content[0].text)
