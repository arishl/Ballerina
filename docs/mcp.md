# Connect a coding agent

With Python 3.10 or later and `pipx`, install from the Ballerina checkout:

```sh
pipx install .
```

If you prefer a project environment, use these commands instead:

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
```

Both methods provide `ballerina` and `ballerina-mcp`. If you use `.venv`, keep it after registration. Activate it in a new shell before you run the setup commands.

## Register the project

Change to the C or C++ project you want to inspect. Put `clang` and `clang++` on `PATH`. Check the configuration:

```sh
ballerina doctor --workspace "$PWD" -p build
```

`build` must contain a trusted `compile_commands.json`. Without a database, omit `-p build` from **both** setup commands. Ballerina then uses the host compiler defaults. The database selects executable programs. The workspace restricts source selection, but it is not a compiler sandbox.

Choose one client:

**Pi**

```sh
pi mcp add -l ballerina -- "$(command -v ballerina-mcp)" --workspace "$PWD" -p build
```

Start Pi in the project. Review the project trust prompt. Pi ignores project configuration until you trust the project. Use `/reload` in an existing session. Check the connection with `/mcp`.

**Codex**

```sh
codex mcp add ballerina -- "$(command -v ballerina-mcp)" --workspace "$PWD" -p build
codex mcp list
```

Start a new session. This registration selects a fixed workspace, even if you start Codex in another directory.

**Other clients**

Use the absolute path from `command -v ballerina-mcp` as the stdio executable. For example:

```json
{
  "mcpServers": {
    "ballerina": {
      "command": "/path/to/.venv/bin/ballerina-mcp",
      "args": ["--workspace", "/path/to/project", "-p", "build"]
    }
  }
}
```

## Check the tools

Ask the agent to call `doctor`. Check the workspace and the database entry count. Then try the [CMake example](workflow.md).

| Tool | Use |
| --- | --- |
| `inspect` | Set `emit=remarks` and `line` for an exact source line. Set `emit=ir` and `symbol` for one LLVM function. Omit these filters for the full report. |
| `compare` | Compare two optimization levels. Set `full=true` to include both complete outputs with the diff. |
| `inspect_artifact` | Search for a function in a compiled file. Select a signature to see its instruction bytes and source locations. |
| `compare_benchmarks` | Compare two Google Benchmark JSON files inside the workspace. Check input and context warnings first. |
| `save_baseline` | Save one function's IR. Keep the returned baseline ID. |
| `compare_baseline` | Recompile the saved function with the same requested settings. Check `warning` before you interpret `diff`. |

If a source has several build entries, `inspect` lists the choices. Use the one-based `entry` number on the next call. The server keeps the latest 16 baselines in memory. Restarting the server clears them.
