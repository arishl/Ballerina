# Connect a coding agent

Use a client that supports MCP over standard input and output. Ballerina does not open a network port.

## Set up the server

From the Ballerina repository, run these commands with Python 3.10 or later. Put `clang` and `clang++` on the server's `PATH`.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-mcp.txt
BALLERINA="$PWD"
PROJECT="$PWD"
```

For another project, set `PROJECT` to its absolute path. Select only a trusted project. The workspace limits the choice of source file. It does not isolate the compiler from the file system.

## Register one client

**Pi** — run this command in the project where you use Pi:

```sh
pi mcp add -l ballerina -- "$BALLERINA/.venv/bin/python" "$BALLERINA/ballerina_mcp.py" --workspace "$PROJECT"
```

Use `/reload` in an open Pi session. Check the connection with `/mcp`.

**Codex** — run:

```sh
codex mcp add ballerina -- "$BALLERINA/.venv/bin/python" "$BALLERINA/ballerina_mcp.py" --workspace "$PROJECT"
codex mcp list
```

Start a new Codex session. The registration points to the selected workspace, even if you start Codex in another directory.

**Other clients** — use the same executable and arguments in the client's stdio configuration. Replace the example paths:

```json
{
  "mcpServers": {
    "ballerina": {
      "command": "/path/to/ballerina/.venv/bin/python",
      "args": ["/path/to/ballerina/ballerina_mcp.py", "--workspace", "/path/to/project"]
    }
  }
}
```

To use project build settings, append `-p build` to the server arguments. `build` must contain a trusted `compile_commands.json`. This file selects the compiler executable. Without `-p`, the server uses Clang defaults.

## Check the connection

With the Ballerina repository as the workspace, ask:

> Call the Ballerina `inspect` tool for `examples/sum.c`. Set `emit` to `remarks`, `opt` to `2`, and `pass_filter` to `vectorize`. Show the compiler remark.

Use `compare` to see the difference between two optimization levels. Both tools return the same report fields as the CLI with `--json`. For remarks, read `diagnostics`. For a comparison, read `diff`.
