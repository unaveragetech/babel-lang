# Babel Language Support Matrix

What each target supports, as measured by the conformance suite
(`tests/conformance/`, 90 programs; see [CONFORMANCE_GAPS.md](CONFORMANCE_GAPS.md)
for the per-case matrix). Every case must print exactly what the reference
interpreter prints.

| Target | Conformance | Notes |
|---|---|---|
| Python | 90 / 90 | Also the only target with `IMPORT`, pointers, slices and dictionaries |
| JavaScript | 87 / 87 | 3 Python-only cases skipped |
| TypeScript | 87 / 87 | Compiled with `tsc --strict` in CI |
| Java | 87 / 87 | |
| Rust | 87 / 87 | |
| C | 87 / 87 | Also run under ASan/UBSan/LeakSanitizer in CI |
| C++ | 87 / 87 | Also run under ASan/UBSan/LeakSanitizer in CI |

## Supported on every target

- Arithmetic (true division, clock-style modulo, signed 64-bit whole numbers;
  JavaScript/TypeScript exact to ±(2^53 − 1) and loudly refusing beyond it)
- One error contract: overflow, division/remainder by zero (decimals included)
  and out-of-bounds indexing stop the program on every target
- List concatenation (`[1, 2] + [3]`), exact runtime powers (`3 ** n` with
  `n = 34` is exact; `2 ** n` with `n = -1` is `0.5`; `2 ** 63` overflows
  loudly), left-to-right argument evaluation, loop bounds captured once
  and for-each over a snapshot
- Enforced annotations: `x: int` rejects `1.5` and `1.0` at assignment,
  call, return and append on every target (whole numbers widen to `float`
  and to the whole-or-decimal `number` type, nothing else converts)
- Whole-number positions: fractional or integral-decimal list/text
  positions, range bounds/steps and MEM sizes/positions/values are errors
  everywhere, never truncation or `undefined`
- Text: joining with `+`, comparison, character indexing (Unicode, negative positions from the end)
- Lists: literals, nested lists, lists of objects, shared-reference mutation through parameters, value equality
- `sum(xs)`, `min(xs)` / `max(xs)` and variadic `min(a, b, c)`: checked
  everywhere (whole-number sum overflow is an error; `min`/`max` of an
  empty list is an error)
- `if` / `else if` / `else`, `while`, counted `for`, `for each`, `break` / `continue`
- Functions: recursion, mutual recursion, typed or inferred signatures, early return
- Classes: constructors, methods, object sharing, list fields
- Portable memory helpers (`MEM_NEW`, `MEM_GET`, `MEM_SET`, `MEM_LEN`)
- Comments, keyword-named variables, reserved-name remapping per target
  (a Babel variable called `printf` or `class` still compiles everywhere)

Types are inferred from the whole program (`babel_typer.py`); annotations
(`score: int`) are optional, help when inference cannot tell, and are
enforced where written (see above). `number` is the whole-or-decimal type
of `int ** int`; it can also be written as an annotation. A `number`
remembers whether it is whole or decimal on every target — JavaScript and
TypeScript carry it as a tagged value on `number`-typed paths only, so
plain `int`/`float` programs generate plain JS numbers — and a decimal
`number` (even `3.0`, or `1 ** -1`) is refused where `int` is declared,
in every context: assignment, parameter, return, append, index store,
list position, range bound and MEM argument. `[1, 2.0]` is
`array[number]`: each element keeps its whole/decimal identity.

A written `array[T]` annotation puts its element contract on the list
object itself: mutation through any alias (`ys = xs`, a parameter, a
class field, a nested list, a `for each` loop variable over nested rows)
is checked against `T` on every target, and aliases stay aliases —
appending a valid element through one name is visible through the
other. Remainder takes the sign of the divisor at every magnitude,
including 64-bit boundaries (`9223372036854775806 % 9223372036854775807`
is itself, on the targets that carry full 64-bit whole numbers), and
`number` equality and membership (`1 in [1.0]`, `[1] == [1.0]` as
`array[number]`) compare by value on every target; class instances
compare by identity. Converting a list to a wider element type
(`array[int]` where `array[float]` or `array[number]` is declared, and
the nested equivalents) copies it, at assignment, parameter and return
boundaries alike: mutating the converted list never reaches back into
the original.

## Interpreter / Python target only

- `IMPORT` of Python modules and `IMPORT BABEL` file modules
- Pointers (`ADDRESS OF`, `DEREF`)
- Slices and dictionaries
- `sorted(xs)` and the Python-style casts `str(x)`, `int(x)`, `float(x)`,
  `bool(x)` (their semantics are Python's; use `+ ""` joining and
  annotations for portable code)

Translating a program that uses these to another target is refused with a
message naming the feature, rather than producing code that behaves
differently.

## Known edges

Documented in full in the [Blue Paper](BLUE_PAPER.md), section 6. The error
contract above is implemented on every target and covered by negative tests
(`tests/test_error_contract.py`): each error program must fail everywhere,
not print a wrong value. Remaining honest limits:

- JavaScript/TypeScript whole numbers stop at ±(2^53 − 1) with a loud error
  rather than full 64-bit range (no BigInt yet).
- Generated C frees through an exit-time arena with O(1) intrusive-header
  tracking (LeakSanitizer-clean in CI), which is not a garbage collector
  for long-running programs; grown list buffers are retained until exit.
- Very large decimal values may print in different formats per target; the
  value is finite and equal, the spelling may differ.
- Reusing one loop variable for nested rows of two different declared
  types (`array[array[int]]` rows, then `array[array[number]]` rows) is
  refused at compile time on compiled targets — one variable has one
  type there, and widening it would detach the row from its grid. Use a
  second loop variable name.
- An unannotated parameter that receives declared lists of different
  element types (say `array[int]` at one call and `array[float]` at
  another) takes the narrowest contract on compiled targets, so the
  wider call fails loudly instead of detaching; annotate the parameter
  (`array[float]`, which copies on widening) to accept both.

## IDE

The browser IDE (`babel ide`, or `python start_ide.py` in a clone) runs programs with
`BABEL_RESTRICT_IMPORTS=1`: `IMPORT` is limited to a safe standard-library
allowlist (math, random, statistics, datetime, time, json, re,
itertools, collections) and `IMPORT BABEL` is refused; `str.format` and
`string.Formatter` are also refused, since format specs can reach private
attributes. The allowlist is a seatbelt, not a sandbox: allowed modules can
still burn CPU (`re`, `itertools`, `time.sleep`), bounded by the IDE's run
timeout. The IDE server only answers requests from localhost and requires
exact same-origin (scheme, host and port) when an `Origin` header is
present, since it executes the programs it is sent. Running from the command line has no such
restriction: a Babel program there is as trusted as a Python program.
