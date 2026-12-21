# Unilingua Programming Language - Complete User Guide

## Table of Contents
1. [What is Unilingua?](#what-is-unilingua)
2. [Getting Started](#getting-started)
3. [Language Syntax](#language-syntax)
4. [Examples](#examples)
5. [Compilation Guide](#compilation-guide)
6. [Python Library Integration](#python-library-integration)
7. [Known Limitations](#known-limitations)
8. [Best Practices](#best-practices)
9. [Why Unilingua for programmers?](#why-unilingua-for-programmers)

---

## What is Unilingua?

Unilingua is an **expressive, interpreted programming language** that compiles to 7 different target languages:
- Python
- JavaScript
- TypeScript
- Java
- Rust
- C
- C++

### Key Features
- **Simple, readable syntax** - English-like keywords instead of symbols
- **Cross-language compilation** - Write once, compile to multiple languages
- **Python integration** - Direct access to Python libraries (when compiling to Python)
- **Type annotations** - Optional return type declarations for functions
- **No semicolons** - Clean, statement-based syntax

### Design Philosophy
Unilingua prioritizes readability and expressiveness over strict typing. It's designed to make it easy to write code that can be translated to multiple programming languages without major rewrites.

## Why Unilingua for programmers?

If teammates ask, "why not just write native code in each language?", use:

- `docs/archive/WHY_UNILINGUA_FOR_PROGRAMMERS.md`

It explains the tradeoffs, where Unilingua is actually useful, where it is not, and includes a concrete cross-language example from this repository.

---

## Getting Started

### Prerequisites
- Python 3.7 or later
- Optionally: Node.js (for JavaScript/TypeScript), Java compiler (for Java), Rust compiler (for Rust), GCC (for C/C++)

### Installation
```bash
# Simply place unilingua_interpreter.py in your project directory
# Run Unilingua scripts with:
python unilingua_interpreter.py your_script.uni [target_language]
```

### Basic Execution
```bash
# Interpret and run the script
python unilingua_interpreter.py hello.uni python

# Compile to JavaScript
python unilingua_interpreter.py hello.uni js

# Generate and run compiled code
python unilingua_interpreter.py hello.uni ts
```

### IDE Workflow (Recommended)

Start the IDE:

```bash
python start_ide.py
```

Recommended authoring loop:

1. Write or load Unilingua source
2. Run the program (`Run` button or `Ctrl/Cmd + Enter`)
3. Review **Diagnostics** + **Type Hints**
4. Inspect **Compiled** target code
5. Open **Sequence** for full pipeline trace (strict checks, generation, execution)

New IDE additions included in recent updates:

- **Full Sequence Trace** (non-truncated step details)
- **Playground tab** (drag/drop blocks, reorder, edit, series preview, export to editor)
- **Workflow quick actions** in the sidebar

---

## Language Syntax

### Variables and Assignment

**SET** statement declares and assigns variables:
```unilingua
SET x TO 5
SET message TO "Hello, World"
SET numbers TO [1, 2, 3, 4, 5]
```

### Data Types
- **Integers**: `SET count TO 10`
- **Strings**: `SET name TO "Alice"`
- **Arrays**: `SET items TO [1, 2, 3]`
- **Booleans**: `SET flag TO true` or `SET flag TO false`

### Output

Use **PRINT** to display values:
```unilingua
PRINT "Hello, World"
PRINT "Count: " + 42
PRINT x
PRINT "List: " + my_array
```

### Functions

Define functions with **DEFINE**:
```unilingua
DEFINE function_name(param1: int, param2: string) -> int
    SET result TO param1 + 5
    RETURN result
END FUNCTION
```

Call functions with **CALL**:
```unilingua
SET value TO CALL my_function WITH 10 AND "test"
SET result TO CALL add WITH 3 AND 7
```

### Classes and reusable components

Use `CLASS` to package reusable state + behavior, then construct with `NEW`:

```unilingua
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
PRINT "Counter: " + CALL c.inc WITH 5
```

- Method calls use `CALL instance.method ...`
- Both `self.field` and `this.field` are accepted in method bodies
- Works across Python, JS, TS, Java, Rust, C, and C++ targets

### Portable memory primitives

For buffer-style data workflows that stay cross-target, use `MEM_*` helpers:

```unilingua
SET buf TO CALL MEM_NEW WITH 4
CALL MEM_SET WITH buf AND 0 AND 11
CALL MEM_SET WITH buf AND 1 AND 29
PRINT "len=" + CALL MEM_LEN WITH buf
PRINT "value=" + CALL MEM_GET WITH buf AND 1
```

- `MEM_NEW(size)` allocates a zeroed integer buffer
- `MEM_GET(buf, idx)` reads an index
- `MEM_SET(buf, idx, value)` writes an index
- `MEM_LEN(buf)` returns current length

### Control Flow

#### IF/ELSE Statements
```unilingua
SET age TO 20
IF age >= 18
    PRINT "Adult"
ELSE
    PRINT "Minor"
END IF
```

#### FOR Loops (iterate over arrays)
```unilingua
SET numbers TO [1, 2, 3, 4, 5]
FOR num IN numbers
    PRINT "Number: " + num
END FOR
```

#### WHILE Loops
```unilingua
SET count TO 0
WHILE count < 10
    PRINT "Count: " + count
    SET count TO count + 1
END WHILE
```

#### Loop Control
```unilingua
FOR i IN [1, 2, 3, 4, 5]
    IF i = 3
        BREAK
    END IF
    PRINT i
END FOR

FOR i IN [1, 2, 3, 4, 5]
    IF i = 2
        CONTINUE
    END IF
    PRINT i
END FOR
```

### Operators

**Arithmetic:**
```unilingua
SET sum TO 10 + 5          COMMENT Addition
SET diff TO 10 - 5         COMMENT Subtraction
SET product TO 10 * 5      COMMENT Multiplication
SET quotient TO 10 / 5     COMMENT Division
SET remainder TO 10 % 3    COMMENT Modulo
```

**Comparison:**
```unilingua
SET x TO 10
IF x = 5
    PRINT "Equal"
END IF
IF x > 5
    PRINT "Greater"
END IF
IF x < 5
    PRINT "Less"
END IF
IF x >= 5
    PRINT "Greater or equal"
END IF
IF x <= 5
    PRINT "Less or equal"
END IF
```

**Logical:**
```unilingua
IF x > 5 AND y < 10
    PRINT "Both true"
END IF
IF x > 5 OR y < 10
    PRINT "At least one true"
END IF
```

### String Operations

**Concatenation:**
```unilingua
SET greeting TO "Hello" + " " + "World"
SET message TO "Value: " + 42
PRINT greeting
```

**Length:**
```unilingua
SET text TO "Hello"
SET len TO LENGTH OF text
PRINT "Length: " + len
```

### Array Operations

**Create arrays:**
```unilingua
SET numbers TO [1, 2, 3, 4, 5]
SET mixed TO [10, 20, 30]
```

**Get length:**
```unilingua
SET arr TO [1, 2, 3]
SET size TO LENGTH OF arr
```

**Iterate:**
```unilingua
FOR item IN my_array
    PRINT item
END FOR
```

### Comments

```unilingua
COMMENT This is a comment
SET x TO 5 COMMENT Inline comment too
PRINT x
```

### Importing Python Libraries

When compiling to Python, import modules with **IMPORT**:
```unilingua
IMPORT math
IMPORT random

SET pi TO math.pi
SET root TO math.sqrt(16)
SET angle TO math.sin(pi / 2)

SET random_num TO random.random()
```

---

## Examples

### Example 1: Factorial Function
```unilingua
DEFINE factorial(n: int) -> int
    IF n <= 1
        RETURN 1
    ELSE
        SET next_n TO n + -1
        RETURN n * CALL factorial WITH next_n
    END IF
END FUNCTION

PRINT "5! = " + CALL factorial WITH 5
```

**Output:** `5! = 120`

### Example 2: Array Sum
```unilingua
DEFINE sum_array(arr: int) -> int
    SET total TO 0
    FOR num IN arr
        SET total TO total + num
    END FOR
    RETURN total
END FUNCTION

SET numbers TO [10, 20, 30, 40, 50]
SET result TO CALL sum_array WITH numbers
PRINT "Sum: " + result
```

*(Tip: for best cross-target typing, prefer `arr: array[int]`.)*

**Output:** `Sum: 150`

### Example 3: String Processing
```unilingua
SET name TO "Unilingua"
SET greeting TO "Hello, " + name

SET items TO [1, 2, 3, 4, 5]
PRINT "Array has " + LENGTH OF items + " items"

IF LENGTH OF name > 3
    PRINT "Name is long"
ELSE
    PRINT "Name is short"
END IF
```

**Output:**
```
Array has 5 items
Name is long
```

### Example 4: Python Integration
```unilingua
IMPORT math
IMPORT datetime

SET pi_value TO math.pi
SET sqrt_result TO math.sqrt(25)

PRINT "Pi: " + pi_value
PRINT "Square root of 25: " + sqrt_result
```

---

## Compilation Guide

### Target Languages and Aliases

| Language | Alias | Execution |
|----------|-------|-----------|
| Python | `python` | Direct execution |
| JavaScript | `js` | Requires Node.js |
| TypeScript | `ts` | Requires TypeScript compiler |
| Java | `java` | Requires javac/java |
| Rust | `rust` | Requires Rust compiler |
| C | `c` | Requires gcc |
| C++ | `cpp` | Requires g++ |

### Validation-first command flow

```bash
# Parse + semantic + strict diagnostics only
python unilingua_interpreter.py program.uni check --strict

# Compile + run target output
python unilingua_interpreter.py program.uni java
python unilingua_interpreter.py program.uni rust
python unilingua_interpreter.py program.uni c
python unilingua_interpreter.py program.uni cpp
```

### Basic Compilation
```bash
# Compile to Python and run
python unilingua_interpreter.py program.uni python

# Compile to Python and force full runtime helper prelude (legacy compatibility)
python unilingua_interpreter.py program.uni python --full-runtime-helpers

# Compile to JavaScript
python unilingua_interpreter.py program.uni js

# Compile to TypeScript
python unilingua_interpreter.py program.uni ts

# Compile to Java
python unilingua_interpreter.py program.uni java

# Compile to Rust
python unilingua_interpreter.py program.uni rust
```

### Runtime Helper Emission

- By default, Unilingua emits only helper/runtime functions that your program actually uses.
- Use `--full-runtime-helpers` when you need the older full helper prelude for compatibility or tooling expectations.

### Rule files + generator architecture

Unilingua currently uses two complementary layers:

1. **Core transpiler path** in `unilingua_interpreter.py`
    - parsing, semantic validation, strict diagnostics, code generation, run orchestration
2. **Language rule modules** in `lang_rules/`
    - style/rule abstractions (`base_rules.py`, `*_rules.py`, `*_style.py`)

When adding a feature, keep both layers aligned where that feature is represented.

### Inspecting Generated Code
By default the generated program goes to a fresh temporary build directory
(printed as `Compiled to ...`), so nothing in your folder is created or
overwritten. To keep it at a path you choose, pass `-o`:

```bash
unilingua program.uni c -o program.c
unilingua program.uni python --output program.py
```

The default names inside the build directory are `output.py`, `output.js`,
`output.ts`, `Output.java`, `output.rs`, `output.c` and `output.cpp`.
Unknown flags are errors. A failed compile never runs an executable left
over from an earlier program.

---

## Python Library Integration

### How It Works
When your Unilingua script compiles to Python with `IMPORT` statements, the generated Python code has direct access to those libraries.

### Common Libraries

#### Math
```unilingua
IMPORT math

SET pi TO math.pi
SET result TO math.sqrt(16)
SET sine_val TO math.sin(0)
PRINT "Pi: " + pi
PRINT "Sqrt(16): " + result
```

#### Random
```unilingua
IMPORT random

SET random_val TO random.random()
SET random_int TO random.randint(1, 100)
PRINT "Random: " + random_val
```

#### String Operations
```unilingua
IMPORT string

COMMENT String module provides constants
SET digits TO string.digits
SET letters TO string.ascii_letters
```

### Limitations
- Only available when compiling to Python
- Must use proper module.function() syntax
- Complex library operations may need custom code

---

## Known Limitations

### Type System
1. **Optional type system** - Unilingua supports optional type annotations, and the compiler now uses those annotations for safer code generation in TypeScript, Java, and Rust.
2. **Statically-typed languages** (TypeScript, Java, Rust) now use inferred and declared types to generate correct function signatures and string operations.
3. **Explicit annotations are recommended** when compiling across multiple targets, especially for strings, arrays, and function return values.

### Language-Specific Support

#### Fully Supported (7 languages for core validated features)
- ✅ **Python** - All features including imports and runtime-only features
- ✅ **JavaScript** - All features
- ✅ **TypeScript** - Full typed output with string and number operations
- ✅ **Java** - Full typed output with string and number operations
- ✅ **Rust** - Full typed output with string and number operations
- ✅ **C/C++** - Core feature set compiles and runs; advanced string/array combinations still have limitations

#### Limitations to be aware of
- ⚠️ **C/C++** - `IntList` currently supports integer arrays; string-array support is limited and may require additional runtime glue.
- ⚠️ **Type inference** is conservative: unknown identifiers default to `int` unless explicitly annotated.
- ⚠️ **Python IMPORT** is only available when targeting Python.

### What Doesn't Work
1. Deeply nested or mixed-type arrays in C/C++ beyond integer arrays
2. Complex dynamic typing patterns in statically-typed targets without explicit annotations
3. Exception handling
4. Low-level pointer arithmetic outside basic `ADDRESS OF`/`DEREF`

### Newly Available Advanced Features
- ✅ `CLASS`/`NEW` reusable object patterns now compile across all 7 targets.
- ✅ Portable memory helpers (`MEM_NEW`, `MEM_GET`, `MEM_SET`, `MEM_LEN`) are available across all 7 targets.

### Recommended Workarounds
1. **For cross-target string functions:** use explicit `string` annotations on parameters and return types
2. **For arrays:** use `array[int]`, `array[string]`, or `array[float]` explicitly to guide generation
3. **For C/C++ target validation:** compile generated output with your local toolchain and adjust runtime support as needed
4. **For deep recursion:** Refactor to iterative approach
5. **For type safety:** Keep functions returning clearly typed values

---

## Best Practices

### 1. Function Design
- Keep functions focused on single operations
- Use clear parameter names
- Declare return types explicitly

```unilingua
DEFINE add_numbers(a: int, b: int) -> int
    RETURN a + b
END FUNCTION
```

### 2. String Handling
- Use string concatenation for output
- Avoid complex string operations
- Keep strings in Python for complex manipulation

```unilingua
COMMENT Good - simple concatenation
SET message TO "Hello" + " " + name

COMMENT Avoid - complex operations
SET reversed TO some_complex_string_function()
```

### 3. Arrays and Loops
- Use FOR loops for array iteration
- Prefer simple operations over nested loops
- Keep array contents homogeneous

```unilingua
COMMENT Good - simple iteration
FOR item IN my_array
    PRINT item
END FOR

COMMENT Avoid - deeply nested loops
FOR i IN array1
    FOR j IN array2
        FOR k IN array3
            PRINT i
        END FOR
    END FOR
END FOR
```

### 4. Target Language Choice
- **Python**: Best for scripts, imports, string operations
- **JavaScript**: Best for web applications, dynamic code
- **Java**: Best for enterprise applications, integer operations
- **Rust**: Best for performance-critical code, integer operations

### 5. Testing
- Test your script with `python unilingua_interpreter.py script.uni python` first
- Then compile to target language: `python unilingua_interpreter.py script.uni [language]`
- Check generated code for optimizations

### 6. Module Organization
- One function per file or logical grouping
- Keep files under 500 lines
- Use clear naming conventions

```unilingua
DEFINE calculate_average(numbers: int) -> int
    SET sum TO 0
    FOR num IN numbers
        SET sum TO sum + num
    END FOR
    RETURN sum / LENGTH OF numbers
END FUNCTION
```

---

## Troubleshooting

### Common Errors

**"unknown statement: COMMENT"**
- Check that COMMENT is on its own line or after complete statements
- Cannot use standalone COMMENT after control structures

**Type errors in TypeScript/Java/Rust**
- Most common cause is ambiguous or missing type annotations in cross-target code
- Solution: add explicit parameter/return/variable types (`string`, `int`, `array[...]`)
- Re-run `check --strict` before compiling to typed targets

**RecursionError in Python**
- Deep recursion exceeds Python's stack limit
- Solution: Refactor recursive functions to iterative loops
- Or: Compile to JavaScript or Rust for higher stack limits

**Compilation failures for C/C++**
- Verify gcc/g++ is installed and in PATH
- Check generated output.c/output.cpp files
- Note: some MinGW setups may return non-zero compiler status even when executable is produced
- If available, use clang/clang++ as alternative toolchains

**Reserved keyword collisions in generated targets**
- Unilingua now auto-remaps conflicting function/class names when needed by a target language.
- Example: names such as `double` may be rewritten in Java/C/C++ output to preserve compilability.
- This rewrite is expected and semantics-preserving.

**Rust ownership/borrow errors with arrays**
- Prefer explicit array annotations in function signatures (for example `array[int]`).
- Array arguments in Rust output are emitted/used with borrowing where required.
- If debugging generated Rust, check whether parameter type is borrowed (`&Vec<i32>`) vs owned (`Vec<i32>`).

**Playground export behavior**
- Unilingua blocks are exported as executable Unilingua code.
- Non-Unilingua blocks are exported as `COMMENT` lines by design, so mixed-language notes remain documented without breaking Unilingua parsing.

---

## Summary

Unilingua is a powerful tool for writing portable programs that compile to multiple languages. It works best for:
- ✅ Numeric computations
- ✅ Control flow and loops
- ✅ Array processing
- ✅ Simple function definitions
- ✅ Python library integration

And should be used carefully for:
- ⚠️ Complex string operations
- ⚠️ Deeply recursive functions
- ⚠️ Type-intensive programs (add explicit annotations for TS/Java/Rust/C/C++)

For the best experience, start with Python as your target language, then expand to other languages as your needs grow.
