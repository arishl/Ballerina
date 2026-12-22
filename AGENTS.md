# Working with Ballerina

**Using the tool?** Follow the [compiler investigation skill](.agents/skills/inspect-compiler-output/SKILL.md). Use the compiler tools if the [MCP server](docs/mcp.md) is connected. Otherwise, use the shell commands in the skill.

**Changing the tool?** `ballerina` starts `ballerina_cli.py`. The CLI uses the Python standard library. `ballerina_mcp.py` exposes the same compiler evidence over stdio. `examples/sum.c` is the smoke-test input. `tests/test_cli.py` runs the real CLI against Clang.

- Develop changes on feature branches. Open pull requests for user review. Do not merge them on the user's behalf.
- Start with `./ballerina --help`. Each subcommand has its own `--help`.
- Keep text output useful in a terminal. Keep successful `--json` stdout parseable as one object, without progress messages.
- Treat `schema_version: 1` as an interface. New fields are additive. Test and document changes to existing fields or failure behavior.
- Preserve the recorded working directory. Pass argument lists directly to Clang. Reject unsupported build settings instead of silently changing the build.
- Run `python3 -m unittest discover -s tests -v` for the CLI. For server changes, use `.venv/bin/python -m unittest discover -s tests -v` after the MCP setup. Check for skipped tests.
