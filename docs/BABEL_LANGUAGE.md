# Babel Language Reference

Babel is a human-first language that can run directly through the Babel interpreter or compile to Python, JavaScript, TypeScript, Java, Rust, C, and C++.

## Quick Start

```babel
COMMENT A simple Babel program

DEFINE add(a: int, b: int) -> int
    RETURN a + b
END FUNCTION

SET total TO CALL add WITH 2 AND 3
PRINT "Total: " + total
```

- `DEFINE` declares functions.
- `SET` assigns values to variables.
- `CALL ... WITH` invokes functions.
- `PRINT` writes output.

## Program Structure

A Babel program is a sequence of statements and function definitions. Use `COMMENT` for one-line comments and `DOC` for documentation text.

```babel
COMMENT This line is ignored by the compiler
DOC This is a documentation string

DEFINE greet(name: string) -> void
    PRINT "Hello, " + name
END FUNCTION

CALL greet WITH "Babel"
```

## Friendly Syntax (recommended)

The shortest way to write Babel. Everything below is rewritten into the core statements shown in the rest of this document, so it works on every target. Keywords are case-insensitive.

```babel
COMMENT Indentation closes blocks, so END lines are optional
total = 0
names = ["Ada", "Bob"]

function greet(name: string)
    print "Hello, " + name

function grade(score: int) -> string
    if score >= 90
        return "A"
    else if score >= 80
        return "B"
    else
        return "Keep going"

for each name in names
    greet(name)

for i in 1 to 5
    total += i

repeat 3 times
    print "hey"

print grade(85)
print "total = " + total
```

| Friendly form | Core form |
| --- | --- |
| `x = 5`, `x: int = 5` | `SET x TO 5` |
| `x += 1` (also `-=`, `*=`, `/=`) | `ADD 1 TO x` |
| `greet("Ada", 3)` | `CALL greet WITH "Ada" AND 3` |
| `function f(a, b)` | `DEFINE f(a, b)` |
| `for each x in list` | `FOR x IN list` |
| `for i in 1 to 5` | `FOR i IN RANGE 1 TO 5` |
| `repeat 3 times` | a `FOR` over `RANGE 1 TO 3` |
| indentation / bare `END` | `END IF`, `END FOR`, `END FUNCTION`, ... |

Notes:

- Explicit `END ...` lines still work, and old programs are unchanged.
- Functions can read global variables, but cannot change them: `t = t + 1` inside a function makes a separate local copy. `RETURN` the new value instead. `check --strict` warns when you do this.
- `/` is always decimal division on every target (`7 / 2` is `3.5`).
- `PRINT 1 + 2` prints `3`; as soon as one part is text it joins instead (`PRINT "n=" + 1 + 2` prints `n=12`).
- `RETURN` on its own leaves a function early. A function with no `RETURN value` is void.
- Every target prints the same way: `true`/`false`, whole numbers without `.0`, lists as `[1, 2]`. `%` takes the sign of the divisor (`-7 % 3` is `2`).
- JS, TS, Java, C++, C and Rust are generated from inferred types (`babel_typer.py`), so they behave identically. `python tools/conformance.py` proves it on every feature in `tests/conformance/`.
- Lists passed to functions are shared on Python, JS, TS and Java. On C++ and C, list arguments are copied, so write functions that RETURN what they build.
- Python-only: `IMPORT`, `ADDRESS OF`/`DEREF`, slices and dictionaries.
- Errors name the line and the problem, for example: `Line 2: nope has no value yet. Give it one first, e.g. nope = 0`.

## Variables and Types

Babel supports optional type annotations on function parameters, return values, and `SET` bindings.

```babel
SET name TO "Ada"
SET count TO 3
SET ready TO TRUE
SET ratio: float TO 0.75
SET words: array[string] TO ["hello", "world"]
```

- Untyped values are inferred at compile time when possible.
- Types currently supported include `int`, `float`, `string`, `bool`, `array[T]`, and `void`.
- Explicit types help Babel generate correct code for Java, Rust, TypeScript, C, and C++.

## Expressions and Operators

Babel expressions support arithmetic, comparison, logical operators, and string concatenation.

```babel
SET sum TO 5 + 7
SET product TO 3 * 4
SET is_equal TO (sum = 12)
SET allowed TO is_equal AND TRUE
SET text TO "Hello" + " " + "Babel"
```

### Logical operators

- `AND`
- `OR`
- `NOT`

### Comparison operators

- `=`
- `!=`
- `>`
- `>=`
- `<`
- `<=`

## Functions

Define functions with `DEFINE`, and use `RETURN` to return values. If a function has no return value, use `-> void` or omit the return type.

```babel
DEFINE greet(name: string) -> void
    PRINT "Hello, " + name
END FUNCTION

DEFINE multiply(a: int, b: int) -> int
    RETURN a * b
END FUNCTION

SET result TO CALL multiply WITH 4 AND 7
PRINT "Result: " + result
```

### Function call syntax

- `CALL foo WITH x AND y` for multiple arguments.
- `CALL foo WITH x` for a single argument.
- `CALL foo` (no arguments) is also supported.

## Classes (advanced)

Babel now supports class-style reusable components for production-style domain models.

```babel
CLASS Counter
    DEFINE init(self, seed: int) -> void
        SET self.value TO seed
    END FUNCTION

    DEFINE inc(self, delta: int) -> int
        SET self.value TO self.value + delta
        RETURN self.value
    END FUNCTION
END CLASS

SET counter TO NEW Counter WITH 10
PRINT "Now: " + CALL counter.inc WITH 5
```

- Use `CLASS Name ... END CLASS` for class declarations.
- Use `NEW Name WITH ...` to construct instances.
- Instance methods can be called with `CALL instance.method ...`.
- `self.field` and `this.field` are both accepted in method bodies.

> Current target support for `CLASS`: Python, JavaScript, TypeScript, Java, Rust, C, and C++.

## Conditions

Conditional logic uses `IF`, `ELSE IF`, and `ELSE` with `END IF` to terminate the block.

```babel
SET score TO 88

IF score >= 90
    PRINT "A"
ELSE IF score >= 80
    PRINT "B"
ELSE
    PRINT "Keep going"
END IF
```

## Loops

### WHILE loops

```babel
SET i TO 0
WHILE i < 3
    PRINT i
    ADD 1 TO i
END WHILE
```

### FOR loops

`FOR ... IN RANGE start TO end` iterates inclusively.

```babel
FOR n IN RANGE 1 TO 5
    IF n = 2
        CONTINUE
    END IF
    IF n = 5
        BREAK
    END IF
    PRINT n
END FOR
```

- `STEP` may be used to change the increment.
- `RANGE` values are inclusive of both endpoints.

## Lists and Arrays

Babel supports array literals, indexing, appending, and `LENGTH OF`.

```babel
SET numbers TO [1, 2, 3]
APPEND 4 TO numbers
SET numbers[1] TO 20

PRINT numbers
PRINT numbers[0]
PRINT LENGTH OF numbers
```

### Arrays with types

```babel
SET names: array[string] TO ["Alice", "Bob"]
SET flags: array[bool] TO [TRUE, FALSE]
```

### Access and assignment

```babel
SET first TO names[0]
SET names[1] TO "Charlie"
```

## Python Runtime Features

Some features are runtime-only and currently supported when running Babel through the Python interpreter.

### Python library interop

```babel
IMPORT math
SET value TO math.sqrt(81)
PRINT "Sqrt: " + value
```

Alias imports:

```babel
IMPORT statistics AS stats
SET mean TO stats.mean([2, 4, 6])
PRINT "Mean: " + mean
```

From the command line, `IMPORT` can load any Python module, so a Babel
program is as trusted as a Python program. In the browser IDE it is
restricted to a safe allowlist (math, random, statistics, datetime, time,
json, re, string, itertools, collections), and `IMPORT BABEL` is refused;
see [LANGUAGE_SUPPORT_MATRIX.md](LANGUAGE_SUPPORT_MATRIX.md#ide).

### Pointer-style references

Experimental runtime references work only in Python mode.

```babel
SET count TO 10
SET p TO ADDRESS OF count
SET DEREF p TO 42
PRINT "Count: " + count
PRINT "Deref: " + DEREF p
```

- `ADDRESS OF name` creates a pointer-like reference.
- `DEREF expr` reads the value.
- `SET DEREF expr TO value` writes through the reference.

### Portable memory helpers

For cross-target-safe memory-like buffer operations, Babel provides `MEM_*` helpers:

```babel
SET buf TO CALL MEM_NEW WITH 4
CALL MEM_SET WITH buf AND 0 AND 11
CALL MEM_SET WITH buf AND 1 AND 29
PRINT "len=" + CALL MEM_LEN WITH buf
PRINT "second=" + CALL MEM_GET WITH buf AND 1
```

- `MEM_NEW(size)` allocates a zero-initialized integer buffer.
- `MEM_GET(buf, idx)` reads an index.
- `MEM_SET(buf, idx, value)` writes an index.
- `MEM_LEN(buf)` returns buffer length.

### Babel module imports

Import other Babel files at runtime.

```babel
IMPORT BABEL "./math_mod.bbl" AS math_mod
PRINT "Value: " + math_mod.module_value
PRINT "Times2: " + math_mod.times2(5)
```

- Quoted paths are file paths.
- Unquoted module specs resolve to `.bbl` files.
- Imports are cached and cyclic imports are rejected.

## Supported Targets

Babel can compile to the following targets:

- `python`
- `js`
- `ts`
- `java`
- `rust`
- `c`
- `cpp`

## Command Line Usage

Compile or run a Babel program using the interpreter.

```bash
python babel_interpreter.py tests/bbl/test.bbl python
python babel_interpreter.py tests/bbl/test.bbl js
python babel_interpreter.py tests/bbl/test.bbl ts
python babel_interpreter.py tests/bbl/test.bbl java
python babel_interpreter.py tests/bbl/test.bbl rust
python babel_interpreter.py tests/bbl/test.bbl c
python babel_interpreter.py tests/bbl/test.bbl cpp
python babel_interpreter.py tests/bbl/test.bbl run
python babel_interpreter.py tests/bbl/test.bbl check
python babel_interpreter.py tests/bbl/test.bbl check --strict
python babel_interpreter.py tests/bbl/test.bbl python --full-runtime-helpers
```

- `run` executes the Babel program in interpreter mode.
- `check` performs static syntax and semantic checks.
- `check --strict` enables additional diagnostics like undefined variables and unreachable statements.

## Target Notes and Limitations

- All seven targets (`python`, `js`, `ts`, `java`, `rust`, `c`, `cpp`) pass the same conformance suite (`python tools/conformance.py`), including lists of lists, lists of objects, list fields on objects, and methods/constructors that read globals.
- Lists and objects are shared references on every target (as in Python): passing one to a function, or assigning it to another variable, shares it, so a change is seen everywhere. Rust uses `Rc<RefCell<..>>`, C++ `std::shared_ptr`, C heap pointers.
- `c` and `cpp` compile with `gcc`/`g++`, falling back to `clang`/`clang++`.
- Only the runtime helpers a program uses are emitted, on every target.
- Whole numbers are signed 64-bit (JavaScript/TypeScript: exact to ±(2^53 − 1), loudly refusing beyond). Overflow, division by zero and out-of-bounds indexing are errors on every target. `[1, 2] + [3]` joins lists; powers are exact (`3 ** 34`), a runtime negative exponent gives a decimal (`2 ** -1` is `0.5`), and `2 ** 63` overflows loudly. Written annotations are enforced (`x: int` rejects `1.5` and `1.0` everywhere; `number` is the whole-or-decimal type of `int ** int`), and positions, range bounds and MEM arguments must be whole numbers. Loop bounds are captured once and for-each walks a snapshot. `LENGTH OF` and indexing on text count characters. `=` on two lists compares their contents. A negative position counts from the end (`xs[-1]` is the last item). The full error contract is in [the Blue Paper](BLUE_PAPER.md), section 6.
- Runtime-only features (`IMPORT`, `ADDRESS OF`, `DEREF`) are rejected for non-Python targets.
- Explicit types improve cross-target generation, especially for strings, arrays, and function signatures.

## Complete Example

```babel
COMMENT A complete Babel program with functions, lists, and loops

DEFINE fibonacci(n: int) -> int
    IF n <= 1
        RETURN n
    ELSE
        RETURN CALL fibonacci WITH n - 1 + CALL fibonacci WITH n - 2
    END IF
END FUNCTION

DEFINE describe_scores(scores: array[int]) -> string
    SET total: int TO 0
    FOR score IN RANGE 0 TO LENGTH OF scores - 1
        SET total TO total + scores[score]
    END FOR
    SET average: float TO total / LENGTH OF scores
    RETURN "Average score: " + average
END FUNCTION

SET values TO [85, 90, 88, 92, 87]
SET summary TO CALL describe_scores WITH values
PRINT summary
```

This program demonstrates:

- function definition and recursion
- typed parameters and return values
- lists with indexing and loops
- string concatenation

## Best Practices

- Use explicit type annotations for `int`, `float`, `string`, `bool`, and `array[T]` when targeting Java, Rust, TypeScript, C, or C++.
- Keep runtime-only features confined to Python targets.
- Prefer `CALL` syntax for all function invocations.
- Use `check --strict` during development to catch undefined variables and unreachable code.
