# Babel Language Support Matrix

What each target supports, as measured by the conformance suite
(`tests/conformance/`, 76 programs; see [CONFORMANCE_GAPS.md](CONFORMANCE_GAPS.md)
for the per-case matrix). Every case must print exactly what the reference
interpreter prints.

| Target | Conformance | Notes |
|---|---|---|
| Python | 76 / 76 | Also the only target with `IMPORT`, pointers, slices and dictionaries |
| JavaScript | 73 / 73 | 3 Python-only cases skipped |
| TypeScript | 73 / 73 | Compiled with `tsc --strict` in CI |
| Java | 73 / 73 | |
| Rust | 73 / 73 | |
| C | 73 / 73 | Also run under ASan/UBSan in CI |
| C++ | 73 / 73 | Also run under ASan/UBSan in CI |

## Supported on every target

- Arithmetic (true division, clock-style modulo, 64-bit whole numbers on compiled targets)
- Text: joining with `+`, comparison, character indexing (Unicode, negative positions from the end)
- Lists: literals, nested lists, lists of objects, shared-reference mutation through parameters, value equality
- `if` / `else if` / `else`, `while`, counted `for`, `for each`, `break` / `continue`
- Functions: recursion, mutual recursion, typed or inferred signatures, early return
- Classes: constructors, methods, object sharing, list fields
- Portable memory helpers (`MEM_NEW`, `MEM_GET`, `MEM_SET`, `MEM_LEN`)
- Comments, keyword-named variables, reserved-name remapping per target
  (a Babel variable called `printf` or `class` still compiles everywhere)

Types are inferred from the whole program (`babel_typer.py`); annotations
(`score: int`) are optional and help when inference cannot tell, e.g. a list
that starts empty and is never filled in the same program.

## Interpreter / Python target only

- `IMPORT` of Python modules and `IMPORT BABEL` file modules
- Pointers (`ADDRESS OF`, `DEREF`)
- Slices and dictionaries

Translating a program that uses these to another target is refused with a
message, rather than producing code that behaves differently.

## Known edges where targets still differ

Documented in full in the [Blue Paper](BLUE_PAPER.md), section 6:

- Division by zero: the interpreter stops with a line number; some targets
  stop with their own message, decimal division may produce infinity.
- Whole numbers past 64 bits: the interpreter stops; compiled targets wrap
  unchecked. JavaScript/TypeScript are exact only up to 2^53.
- Out-of-range list access stops everywhere except a literal index in
  JavaScript/TypeScript (`xs[7]` yields `undefined`).
- Generated C does not free what it allocates — fine for short programs,
  wrong for long-running ones.

## IDE

The browser IDE (`babel ide`, or `python start_ide.py` in a clone) runs programs with
`BABEL_RESTRICT_IMPORTS=1`: `IMPORT` is limited to a safe standard-library
allowlist (math, random, statistics, datetime, time, json, re, string,
itertools, collections) and `IMPORT BABEL` is refused. The IDE server only
answers requests from localhost and refuses cross-origin requests, since it
executes the programs it is sent. Running from the command line has no such
restriction: a Babel program there is as trusted as a Python program.
