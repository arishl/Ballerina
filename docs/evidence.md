# Inspect existing evidence

## Read machine instructions

Use LLVM `llvm-objdump` on `PATH`, or the Xcode `objdump` on macOS. Select a thin Mach-O or ELF object file or executable. Archives and universal binaries are not supported.

```sh
ballerina artifact build/app filter
ballerina artifact build/app 'filter(double)'
```

The first command searches demangled symbol names. If several functions match, the report lists their signatures, addresses, and available source locations. For duplicate signatures, pass `--selection` with the section and address ID from the report.

Read `instructions` for the bytes in file order, the address, and the decoded instruction. `source_locations: unavailable` means LLVM returned no line information for those instructions. A stripped or inlined function can have no symbol. Ballerina reports this condition instead of guessing where the function starts. For symbols without a recorded size, the range extends to the next function or the section end and can include padding.

In Pi or Codex, ask: “Use `inspect_artifact` to show `filter` in `build/app`. If there are overloads, show the choices first.”

## Compare benchmark files

Export **raw repetitions** from Google Benchmark as JSON. Give each input workload a stable ID, for example with `benchmark::AddCustomContext("workload_id", "images-512-v1")`. Use the same ID only for the same data and workload settings.

```sh
ballerina benchmarks before.json after.json
```

The report compares `real_time` by benchmark name. It converts seconds, milliseconds, and microseconds to nanoseconds. Each summary includes the number of repetitions, median, minimum, and maximum. `wall_time_change_percent` is a change in median wall time, not a test of statistical significance.

Ballerina omits that percentage for unmatched names, missing workload IDs, and different recorded contexts. Date, load average, and executable path are not identity checks. Inspect the machine conditions and sample spread before drawing a conclusion. The MCP tool `compare_benchmarks` reads the same format. Neither interface runs benchmark code.
