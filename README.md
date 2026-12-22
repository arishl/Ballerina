<img src="assets/ballerina.svg" width="80" height="80" alt="Ballerina logo: a rose ribbon on charcoal" />

# Ballerina

See the assembly code that Clang produces from C or C++. Use Ballerina in a terminal or with a coding agent.

## Try the example

Use Python 3.8 or later on macOS or Linux. Make sure `clang` is on your `PATH`.

From the repository root, show the assembly code for the `sum` function:

```sh
./ballerina inspect examples/sum.c --opt 2
```

Compare the assembly code at two optimization levels:

```sh
./ballerina compare examples/sum.c --before 0 --after 2
```

The output shows which lines changed. It does not show which version is faster.

## Use your build settings

Use `-p` with the directory that contains `compile_commands.json`. Use only a trusted file. It selects the compiler that Ballerina runs.

```sh
./ballerina inspect src/filter.cpp -p build
```

Replace `src/filter.cpp` and `build` with your paths. Run `./ballerina inspect --help` for other output formats.

## Ask a coding agent

Connect Pi, Codex, or another MCP client with the [local server setup](docs/mcp.md). The server provides two tools: `inspect` and `compare`. No API key is necessary.

For the example workspace, ask:

> Use Ballerina to check the loop in `examples/sum.c` at `-O2`. Did Clang vectorize the loop? Show me the compiler remark.

[Agent instructions](AGENTS.md) · [Compiler investigation skill](.agents/skills/inspect-compiler-output/SKILL.md)
