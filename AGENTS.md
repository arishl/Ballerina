# Working with Ballerina

**Using the tool?** Follow the [compiler investigation skill](.agents/skills/inspect-compiler-output/SKILL.md). It works with a shell and does not require an agent extension.

**Changing the tool?** `ballerina` is both the executable and the implementation. It uses the Python standard library. `examples/sum.c` is the smoke-test input. `tests/test_cli.py` runs the real CLI against Clang.

- Start with `./ballerina --help`. Each subcommand has its own `--help`.
- Keep text output useful in a terminal. Keep successful `--json` stdout parseable as one object, without progress messages.
- Treat `schema_version: 1` as an interface. New fields are additive. Test and document changes to existing fields or failure behavior.
- Preserve the recorded working directory. Pass argument lists directly to Clang. Reject unsupported build settings instead of silently changing the build.
- Run `python3 -m unittest discover -s tests -v`. Check for skipped compiler tests if Clang is missing.
