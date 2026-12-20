# Research report: what has been fixed

Your final research report (BabelSQL, FastDB, the graphics and ray-tracing experiments) listed defects found while stress-testing the compiler. Every one that could be reproduced now has a permanent test in `tests/conformance/` that all seven routes must pass.

| Report item | Priority | Status | Test |
|---|---|---|---|
| Nested indexed assignment (`a[i[j]] = x`, `grid[1][0] = 9`) | P0 | Fixed. The target is parsed with balanced brackets and indices are evaluated once. | `51_nested_index_assign` |
| A scalar and a later loop variable with the same name | P0 | Fixed. They are one variable, as in Python; after the loop it holds the last value. | `52_loop_var_scope` |
| Rust "RefCell already borrowed" when passing `db[i]` to a function that changes `db` | P0 | Fixed. Arguments are evaluated into temporaries before the callee borrows. | `55_arg_is_element_of_mutated_list` |
| Mixing text and numbers with `+` | P1 | Fixed everywhere, including the Python target (it now uses the same expression parser as the interpreter). | `56_string_coercion` |
| User names clashing with library names (`sqrtf`, `printf`, `floor`) | P1 | Fixed with a larger reserved-name list on the C family. | `54_helper_name_clashes` |
| Rust turning `for i in 1 to n` into a giant list | P1 | Fixed. Counted loops are lazy. | `57_big_range` |
| `end` as a variable name; `LENGTH OF` in the middle of an expression | P1 | Fixed. | `53_end_and_length_names` |
| Integer widths: compiled targets wrapped at 32 bits | (design) | Whole numbers are 64-bit on every compiled target. | `57_big_range` |
| Toolchain availability | P1 | `python setup_babel.py` fetches everything and `--check` reports it. | n/a |

## Not done yet

- Configurable build and run timeouts in the runner.
- A separate `tsc --noEmit` type-check gate for TypeScript.
- Sanitizers, randomized differential fuzzing, and CI. Today the conformance suite runs on demand (`python tools/conformance.py`).
- Whole numbers beyond 64 bits (Python's reference interpreter has no limit; compiled targets stop at 64).
- The BabelSQL durability and query-breadth roadmap is application work that lives outside this compiler repo.
