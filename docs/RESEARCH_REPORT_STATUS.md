# Research report: what has been fixed

Your final research report (UnilinguaSQL, FastDB, the graphics and ray-tracing experiments) listed defects found while stress-testing the compiler. Every one that could be reproduced now has a permanent test in `tests/conformance/` that all seven routes must pass.

| Report item | Priority | Status | Test |
|---|---|---|---|
| Nested indexed assignment (`a[i[j]] = x`, `grid[1][0] = 9`) | P0 | Fixed. The target is parsed with balanced brackets and indices are evaluated once. | `51_nested_index_assign` |
| A scalar and a later loop variable with the same name | P0 | Fixed. They are one variable, as in Python; after the loop it holds the last value. | `52_loop_var_scope` |
| Rust "RefCell already borrowed" when passing `db[i]` to a function that changes `db` | P0 | Fixed. Arguments are evaluated into temporaries before the callee borrows. | `55_arg_is_element_of_mutated_list` |
| Mixing text and numbers with `+` | P1 | Fixed everywhere, including the Python target (it now uses the same expression parser as the interpreter). | `56_string_coercion` |
| User names clashing with library names (`sqrtf`, `printf`, `floor`) | P1 | Fixed with a larger reserved-name list on the C family. | `54_helper_name_clashes` |
| Rust turning `for i in 1 to n` into a giant list | P1 | Fixed. Counted loops are lazy. | `57_big_range` |
| `end` as a variable name; `LENGTH OF` in the middle of an expression | P1 | Fixed. | `53_end_and_length_names` |
| Integer widths: compiled targets wrapped at 32 bits | (design) | Whole numbers are signed 64-bit (JS/TS exact to 2^53 − 1, loudly refusing beyond). | `57_big_range` |
| Toolchain availability | P1 | `python setup_unilingua.py` fetches everything and `--check` reports it. | n/a |

## Closed since the first pass

| Item | How |
|---|---|
| Build and run timeouts | `UNILINGUA_BUILD_TIMEOUT` (default 180 s) and `UNILINGUA_RUN_TIMEOUT` (default 60 s) |
| TypeScript type check | the `ts` route compiles with `tsc --strict`, so a type error fails the run |
| Sanitizers | `UNILINGUA_SANITIZE=1` (address and undefined-behaviour checks on Linux/macOS; undefined-behaviour traps on Windows) |
| Randomized differential testing | `python tools/fuzz.py --seed N` |
| CI | `.github/workflows/ci.yml` runs tests, conformance, fuzzing and the sanitizer build on every push |
| Numbers past 64 bits | the interpreter now stops with an error instead of carrying on |
| Overflow, division by zero, out-of-bounds | one error contract on every target, checked arithmetic in generated code, negative tests in `tests/test_error_contract.py` |
| Stale executable after a failed compile | fresh build directory per invocation, compiler must exit 0, regression test in `tests/test_cli.py` |
| Verification passing on incomplete runs | conformance/fuzz fail closed on skips, short counts and child failure (`--allow-skip` to tolerate) |
| Loop bounds, argument order, list concatenation, runtime negative exponents | captured bounds, snapshot for-each, left-to-right sequencing, cases `77`–`81` |
| C memory leaks | arena allocator freed at exit; LeakSanitizer enabled in CI |

## Still open

- JavaScript/TypeScript whole numbers stop at ±(2^53 − 1) with a loud error; full 64-bit would need BigInt.
- The C arena is freed at exit, not a garbage collector.
- The UnilinguaSQL durability and query-breadth roadmap is application work outside this compiler repo.
