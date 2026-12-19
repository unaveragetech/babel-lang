# Babel Language: Complete Reference and Practical Guide

This document is a full, practical reference for the Babel language implemented in this repository. It covers syntax, semantics, execution modes, typing, runtime-only features, multi-target compilation, and recommended patterns.

---

## 1) What Babel is

Babel is a readable, statement-based language designed for:

- **Human-friendly syntax** (`SET`, `IF`, `FOR`, `CALL`, `PRINT`)
- **Interpreter execution** (`run` mode)
- **Cross-language compilation** to:
  - Python (`python`)
  - JavaScript (`js`)
  - TypeScript (`ts`)
  - Java (`java`)
  - Rust (`rust`)
  - C (`c`)
  - C++ (`cpp`)

Babel programs can be validated with syntax and semantic checks before execution/compilation.

---

## 2) CLI usage

From the repo root:

- Run Babel directly:
  - `python babel_interpreter.py your_file.bbl run`
- Compile + run target code through the interpreter pipeline:
  - `python babel_interpreter.py your_file.bbl python`
  - `python babel_interpreter.py your_file.bbl js`
  - `python babel_interpreter.py your_file.bbl ts`
  - `python babel_interpreter.py your_file.bbl java`
  - `python babel_interpreter.py your_file.bbl rust`
  - `python babel_interpreter.py your_file.bbl c`
  - `python babel_interpreter.py your_file.bbl cpp`
- Validate only:
  - `python babel_interpreter.py your_file.bbl check`
  - `python babel_interpreter.py your_file.bbl check --strict`

Runtime helper emission:

- Default: Babel emits only the helper/runtime functions required by the specific program.
- Compatibility mode: pass `--full-runtime-helpers` to force full legacy helper prelude generation.

---

## 3) Core syntax

### 3.1 Variables and assignment

```babel
SET x TO 10
SET message TO "hello"
SET nums TO [1, 2, 3]
```

Typed assignment is supported:

```babel
SET ratio: float TO 0.75
SET names: array[string] TO ["Ada", "Grace"]
```

### 3.2 Printing

```babel
PRINT "Hello"
PRINT "x=" + x
PRINT nums
```

### 3.3 Comments and docs

```babel
COMMENT single-line comment
DOC Inline documentation statement
```

Inline comment usage after code is also supported.

---

## 4) Expressions and operators

### 4.1 Arithmetic

- `+`, `-`, `*`, `/`, `%`

```babel
SET a TO 10 + 2
SET b TO a * 3
SET c TO b % 4
```

### 4.2 Comparison

- `=`, `!=`, `>`, `>=`, `<`, `<=`

```babel
IF score >= 90
    PRINT "A"
END IF
```

### 4.3 Logical

- `AND`, `OR`, `NOT`

```babel
IF score > 80 AND score < 95
    PRINT "good range"
END IF
```

### 4.4 Strings

String concatenation uses `+` and automatically coerces common scalar values during output-oriented expressions.

```babel
PRINT "value=" + 42
```

### 4.5 Built expression forms

- `LENGTH OF expr`
- `RANGE start TO end [STEP step]`

```babel
SET n TO LENGTH OF nums
FOR i IN RANGE 1 TO 5 STEP 2
    PRINT i
END FOR
```

---

## 5) Control flow

### 5.1 IF / ELSE IF / ELSE

```babel
IF x > 0
    PRINT "positive"
ELSE IF x = 0
    PRINT "zero"
ELSE
    PRINT "negative"
END IF
```

### 5.2 WHILE

```babel
SET i TO 0
WHILE i < 3
    PRINT i
    ADD 1 TO i
END WHILE
```

### 5.3 FOR IN

Works with arrays and `RANGE` expressions.

```babel
FOR item IN nums
    PRINT item
END FOR
```

### 5.4 Loop controls

```babel
BREAK
CONTINUE
```

---

## 6) Functions

### 6.1 Definition

```babel
DEFINE add(a: int, b: int) -> int
    RETURN a + b
END FUNCTION
```

### 6.2 Calls

```babel
SET result TO CALL add WITH 2 AND 3
CALL log_message WITH "done"
CALL ping
```

Notes:
- `CALL name WITH ...` supports multiple args using `AND` separators.
- `CALL name` with no args is valid.

---

## 7) Arrays and indexing

```babel
SET numbers TO [1, 2, 3]
APPEND 4 TO numbers
SET numbers[1] TO 20
PRINT numbers[0]
PRINT LENGTH OF numbers
```

Array typing for cross-target accuracy:

```babel
SET points: array[int] TO [10, 20, 30]
SET labels: array[string] TO ["A", "B"]
```

---

## 8) Classes and reusable methods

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

SET c TO NEW Counter WITH 10
PRINT "v=" + CALL c.inc WITH 5
```

Semantics:
- `CLASS Name ... END CLASS` declares a reusable object type.
- `NEW Name WITH ...` constructs an instance.
- `CALL obj.method ...` invokes instance methods.
- Method field access uses `self.field` (or `this.field`).

---

## 9) Portable memory helpers (`MEM_*`)

```babel
SET buf TO CALL MEM_NEW WITH 8
CALL MEM_SET WITH buf AND 2 AND 99
PRINT "len=" + CALL MEM_LEN WITH buf
PRINT "x=" + CALL MEM_GET WITH buf AND 2
```

- `MEM_NEW(size)`
- `MEM_GET(buf, idx)`
- `MEM_SET(buf, idx, value)`
- `MEM_LEN(buf)`

These helpers are designed for cross-target-safe memory-like workflows.

---

## 10) Runtime-only features (Python runtime mode)

These are available when running Babel in Python runtime mode and are rejected for non-Python targets.

### 8.1 Python imports

```babel
IMPORT math
SET root TO math.sqrt(81)
PRINT root
```

Alias support:

```babel
IMPORT statistics AS stats
```

### 8.2 Pointer-like references

```babel
SET x TO 10
SET p TO ADDRESS OF x
SET DEREF p TO 42
PRINT DEREF p
```

### 8.3 Babel module import

```babel
IMPORT BABEL "./lib/tools.bbl" AS tools
PRINT tools.square(5)
```

---

## 11) Static validation modes

### `check`

- Parses program
- Performs semantic checks (e.g., function existence/arity)

### `check --strict`

Adds stronger diagnostics such as:
- Undefined variable reads
- Unreachable statements after `RETURN`, `BREAK`, `CONTINUE`

Recommended development flow:
1. `check --strict`
2. `run`
3. target-specific compile/run

---

## 12) Cross-target compilation tips

1. Prefer explicit function and variable types.
2. Keep arrays homogeneous.
3. Avoid Python runtime-only features for non-Python targets.
4. Validate first using `check --strict`.
5. For typed targets (TS/Java/Rust/C/C++), annotate strings/floats/arrays explicitly.

---

## 13) Known practical constraints

- Deeply mixed-type data structures may require refactoring for typed targets.
- C/C++ support is focused on the implemented core patterns in this project.
- Runtime-only features are intentionally constrained to Python-mode behavior.

---

## 14) Mini end-to-end example

```babel
DEFINE fib(n: int) -> int
    IF n <= 1
        RETURN n
    ELSE
        RETURN CALL fib WITH n - 1 + CALL fib WITH n - 2
    END IF
END FUNCTION

SET n TO 8
PRINT "fib(" + n + ")=" + CALL fib WITH n
```

Run:
- `python babel_interpreter.py example.bbl run`

Compile/run to TypeScript pipeline:
- `python babel_interpreter.py example.bbl ts`

---

## 15) Showcase in this repository

A curated showcase is included under `showcase/`:

- `showcase/basic/`
- `showcase/intermediate/`
- `showcase/advanced/`

Use:

- `python showcase/run_showcase.py`

This executes each showcase script in `run` mode and writes **separate output files** into:

- `showcase/outputs/`

Each output file includes script path, return code, stdout, and stderr.
