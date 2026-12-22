# Inspect a CMake project

The example has two targets. Both targets compile `filter.cpp`, but each target sets a different value for `FILTER_SCALE`. Use CMake, Make, and Clang. From the Ballerina checkout, run:

```sh
cmake -S examples/cmake -B build -G 'Unix Makefiles' \
  -DCMAKE_CXX_COMPILER=clang++ -DCMAKE_BUILD_TYPE=Release
./ballerina doctor --workspace . -p build
./ballerina inspect examples/cmake/filter.cpp -p build
```

The last command stops and lists the matching build entries. Choose an entry by its compile definition or object path. These examples use entry 1.

## Ask about one loop

```sh
./ballerina inspect examples/cmake/filter.cpp -p build --entry 1 \
  --emit remarks --line 8 --pass-filter vectorize --json
```

Read `remarks` for the location and compiler message. Read `optimization` and `command` for the settings. An empty list means Clang gave no matching remark at that exact line. It does not mean the loop is slow. Omit `--line` to see all diagnostics.

With the MCP server connected to this checkout and database, ask:

> Why did Clang vectorize or skip the loop at `examples/cmake/filter.cpp:8` for entry 1? Quote its remark. If there is none, say so.

## Compare a source edit

In an agent session, call `save_baseline` with `source=examples/cmake/filter.cpp`, `symbol=scale`, and `entry=1`. Make your edit. Call `compare_baseline` with the returned ID.

For persistent reports, use the CLI instead. Save the first report before the edit and the second report after it:

```sh
./ballerina inspect examples/cmake/filter.cpp -p build --entry 1 --emit ir --symbol scale --json > before.json
# Make your source edit here.
./ballerina inspect examples/cmake/filter.cpp -p build --entry 1 --emit ir --symbol scale --json > after.json
./ballerina diff-reports before.json after.json
```

Use the exact LLVM symbol without `@`. For overloaded C++ functions, inspect the full IR to find the mangled name. A function that Clang removed has no definition to compare.

The diff covers the IR function body and its definition line, not all module metadata. Ballerina checks the recorded compiler, command, working directory, source path, and symbol. It does not check every header, environment variable, or toolchain file. Use tests to check behavior and a benchmark to measure speed.
