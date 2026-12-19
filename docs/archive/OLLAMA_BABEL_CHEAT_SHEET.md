# Ollama Babel Cheat Sheet (Full Authoring + Diagnostic Grounding)

> Purpose: Give local models a **high-accuracy reference** for writing, reviewing, and debugging Babel code. This file is optimized for RAG and answer consistency.

---

## 1) Babel in One Minute

Babel is a readable source language that runs in interpreter mode or compiles to:

- Python
- JavaScript
- TypeScript
- Java
- Rust
- C
- C++

Pipeline:
1. Parse source → AST
2. Validate semantics (`check`) and strict diagnostics (`check --strict`)
3. Generate target code
4. Optionally compile/execute target runtime

---

## 2) Canonical Babel Grammar Patterns (Use These)

### 2.1 Variables, assignment, output

- `SET name TO value`
- `SET name: type TO value`
- `PRINT expr`
- `ADD value TO name` (increment/update pattern)

Examples:

`SET count TO 3`
`SET label: string TO "ok"`
`PRINT "count=" + count`

### 2.2 Function definition

`DEFINE fn(a: int, b: int) -> int`
`    RETURN a + b`
`END FUNCTION`

No-return function:

`DEFINE log(msg: string) -> void`
`    PRINT msg`
`END FUNCTION`

### 2.3 Canonical call syntax (high priority)

- Function, multiple args: `CALL add WITH 2 AND 3`
- Function, single arg: `CALL square WITH 9`
- Function, no args: `CALL ping`
- Method, with args: `CALL counter.inc WITH 1`
- Method, no args: `CALL greeter.say`

When user asks “no-arg syntax,” answer exactly:

- **No-arg function:** `CALL fn`
- **No-arg method:** `CALL obj.method`

### 2.4 Conditions

`IF cond`
`    ...`
`ELSE IF cond`
`    ...`
`ELSE`
`    ...`
`END IF`

### 2.5 Loops

- While: `WHILE cond ... END WHILE`
- For over RANGE: `FOR i IN RANGE 1 TO 5 [STEP 1] ... END FOR`
- For over array: `FOR item IN items ... END FOR`
- Loop control: `BREAK`, `CONTINUE`

### 2.6 Arrays/lists

- Literal: `SET xs TO [1, 2, 3]`
- Typed literal: `SET xs: array[int] TO [1, 2, 3]`
- Append: `APPEND 4 TO xs`
- Index read: `PRINT xs[0]`
- Index write: `SET xs[1] TO 99`
- Length: `LENGTH OF xs`

### 2.7 Classes and objects

`CLASS Counter`
`    DEFINE init(self, seed: int) -> void`
`        SET self.value TO seed`
`    END FUNCTION`
`    DEFINE inc(self, d: int) -> int`
`        SET self.value TO self.value + d`
`        RETURN self.value`
`    END FUNCTION`
`END CLASS`

- Construct: `SET c TO NEW Counter WITH 10`
- Method call: `CALL c.inc WITH 1` or `CALL c.read`
- Method body fields: `self.field` or `this.field`

### 2.8 Memory helpers (portable)

- `CALL MEM_NEW WITH size`
- `CALL MEM_GET WITH buf AND idx`
- `CALL MEM_SET WITH buf AND idx AND value`
- `CALL MEM_LEN WITH buf`

### 2.9 Comments/docs statements

- Babel comment: `COMMENT text`
- Babel doc text: `DOC text`
- Inline comment after statement is supported.
- **Never use `//` as Babel comment syntax in suggested snippets.**

### 2.10 Statement inventory (quick index)

- Variable/binding: `SET ... TO ...`, `SET ...: type TO ...`, `ADD ... TO ...`
- Output: `PRINT ...`
- Functions: `DEFINE ...`, `RETURN ...`, `END FUNCTION`, `CALL ...`
- Branching: `IF`, `ELSE IF`, `ELSE`, `END IF`
- Loops: `WHILE`, `END WHILE`, `FOR ... IN ...`, `END FOR`, `BREAK`, `CONTINUE`
- Collections: `[ ... ]`, `APPEND ... TO ...`, `name[index]`, `LENGTH OF ...`
- OOP: `CLASS`, `END CLASS`, `NEW`, `CALL obj.method ...`
- Memory: `MEM_NEW`, `MEM_GET`, `MEM_SET`, `MEM_LEN`
- Docs/comments: `COMMENT`, `DOC`
- Runtime-only (Python mode): `IMPORT ...`, `IMPORT ... AS ...`, `IMPORT BABEL ... AS ...`, `ADDRESS OF ...`, `DEREF ...`

### 2.11 Style conventions for generated guidance

When producing examples for users:

1. Prefer uppercase Babel keywords (`SET`, `DEFINE`, `IF`, etc.) for readability.
2. Use 4-space indentation inside blocks.
3. Use explicit types in examples intended for cross-target compilation.
4. Keep examples minimal (5–15 lines) unless user asks for full programs.
5. Use `TRUE` / `FALSE` when showing booleans in Babel examples.

---

## 3) Types: What to Recommend

Supported types:

- `int`
- `float`
- `string`
- `bool`
- `array[T]`
- `void` (function return)

Guidance:

1. For cross-target reliability, explicitly annotate:
   - function params
   - function return type
   - complex local variables
2. Typed targets (TS/Java/Rust/C/C++) benefit strongly from explicit types.
3. Unknown identifiers may be inferred conservatively; annotations reduce surprises.

---

## 4) Operators and Expression Rules

- Arithmetic: `+ - * / %`
- Comparison: `= != > >= < <=`
- Logical: `AND OR NOT`
- Concatenation: `"text" + value`
- Built-ins in expressions:
  - `LENGTH OF expr`
  - `RANGE start TO end [STEP step]`

High-confidence reminders:

- Equality operator in Babel conditions is `=` (not `==`).
- `RANGE start TO end` is **inclusive of both endpoints**.

---

## 5) Runtime-Only vs Portable Features

### Portable (use across all targets)

- Core control flow, functions, arrays, classes, `MEM_*`

### Python-runtime-only (non-portable)

- `IMPORT module`
- `ADDRESS OF var`
- `DEREF expr`
- `IMPORT BABEL ... AS ...` (runtime module loading)

If user compiles non-Python with these features, suggest:

1. target `python`, **or**
2. refactor to portable Babel constructs.

---

## 6) CLI/IDE Flow to Recommend

Suggested loop:

1. `check --strict`
2. run/compile
3. inspect diagnostics + generated code
4. iterate

Commands:

- `python babel_interpreter.py file.bbl check --strict`
- `python babel_interpreter.py file.bbl run`
- `python babel_interpreter.py file.bbl python|js|ts|java|rust|c|cpp`
- `python babel_interpreter.py file.bbl python --full-runtime-helpers` (force legacy full helper prelude)

Runtime helper emission policy:

- Default: Babel emits only helper/runtime functions actually used by the program.
- Compatibility mode: `--full-runtime-helpers` restores full helper prelude generation.

Authoring checklist:

1. Start with a tiny, typed function and one test call.
2. Add control flow and collection logic.
3. Run strict checks early (`check --strict`).
4. Compile to desired targets and inspect generated output.
5. If targeting C/C++, keep data shapes simple and typed.

---

## 7) Known Constraints (Answer Honestly)

1. Advanced mixed string/array patterns in C/C++ can need extra care.
2. C target array runtime is centered on integer-list patterns.
3. Toolchain issues (gcc/g++) are environment/PATH issues, not Babel syntax issues.
4. For complex cross-target programs, explicit typing is highly recommended.
5. Generated helper boilerplate is minimized by default; full helper scaffolding is opt-in.

---

## 8) Troubleshooting Map (Question → Response Pattern)

### Parse / unknown statement

Likely:
- typo keyword
- missing end token (`END IF`, `END FUNCTION`, etc.)

Respond with:
1. first failing line focus
2. corrected canonical syntax
3. tiny runnable patch snippet

### Trick question anchors (must-answer facts)

Use these exact facts when asked:

1. No-arg function call: `CALL fn`
2. No-arg method call: `CALL obj.method`
3. Comment syntax: `COMMENT ...` (not `//`)
4. Equality operator: `=`
5. Range semantics: `RANGE 1 TO 5` includes `1` and `5`
6. Runtime-only features are not portable to non-Python targets (`IMPORT`, `ADDRESS OF`, `DEREF`)
7. `check --strict` catches undefined-variable reads and unreachable statements

### Undefined variable/function

Likely:
- misspelling
- declaration/ordering issue

Respond with:
- exact name check
- where declaration should appear

### Type mismatch

Likely:
- ambiguous inference
- mixed value kinds without annotations

Respond with:
- typed signature/variable fix
- mention `BABEL_TYPE_SYSTEM.md`

### Non-Python portability failure

Likely:
- runtime-only feature usage

Respond with:
- identify non-portable construct
- provide portable rewrite strategy

### C/C++ compile failure in IDE

Likely:
- toolchain not found/misconfigured

Respond with:
- verify gcc/g++ (or clang/clang++) from same backend shell

---

## 9) Canonical Snippets (Model May Reuse)

### 9.1 Function + call

`DEFINE square(n: int) -> int`
`    RETURN n * n`
`END FUNCTION`
`PRINT CALL square WITH 6`

### 9.2 No-arg function and method

`DEFINE ping() -> string`
`    RETURN "pong"`
`END FUNCTION`
`PRINT CALL ping`

`CLASS Light`
`    DEFINE state(self) -> string`
`        RETURN "on"`
`    END FUNCTION`
`END CLASS`
`SET l TO NEW Light`
`PRINT CALL l.state`

### 9.3 Array + range loop

`SET xs: array[int] TO [1, 2, 3]`
`SET total: int TO 0`
`FOR i IN RANGE 0 TO LENGTH OF xs - 1`
`    SET total TO total + xs[i]`
`END FOR`
`PRINT total`

### 9.4 Memory helpers

`SET mem TO CALL MEM_NEW WITH 3`
`CALL MEM_SET WITH mem AND 0 AND 42`
`PRINT CALL MEM_GET WITH mem AND 0`
`PRINT CALL MEM_LEN WITH mem`

---

## 10) Answer Policy for the Model

1. Prefer docs-grounded answers over speculation.
2. If canonical syntax exists, do not say "uncertain".
3. Keep answers concise, then show one tiny valid Babel snippet.
4. Separate:
   - Babel syntax/semantic errors
   - target runtime/toolchain errors
5. Mention file/source references when available.
6. Use Babel syntax in snippets (`COMMENT`, not `//`).
7. If user asks for Babel examples, do not output JavaScript/Python/C-style code unless explicitly requested.
8. For `check --strict` explanations, show Babel-native examples.

### Babel-native strict-check examples

Undefined-variable read example:

`PRINT missing_name`

Unreachable statement example:

`DEFINE f() -> int`
`    RETURN 1`
`    PRINT "unreachable"`
`END FUNCTION`

When asked for strict-check examples, prefer these exact snippets verbatim.

Never output these in Babel examples unless user explicitly asks for another language:

- `let ...`
- `print ...` (lowercase style)
- braces `{ ... }`
- JavaScript/Python pseudocode in place of Babel syntax

---

## 11) Retrieval Priorities

Use this order when context window is tight:

1. `BABEL_LANGUAGE.md` (syntax truth source)
2. `BABEL_COMPLETE_REFERENCE.md` (full behavior)
3. `BABEL_TYPE_SYSTEM.md` (typing + inference)
4. `BABEL_USER_GUIDE.md` (authoring workflow)
5. `LANGUAGE_SUPPORT_MATRIX.md` (portability status)
6. This cheat sheet (response policy + high-signal snippets)

---

## 12) Query Anchors (Improve Retrieval Hit Rate)

- "no-arg function", "call without with" → `CALL fn`
- "no-arg method", "dot call" → `CALL obj.method`
- "function syntax" → `DEFINE ... END FUNCTION`
- "class syntax" → `CLASS ... END CLASS` + `NEW` + method calls
- "type annotation" → `name: type`, `-> return_type`, `array[T]`
- "runtime-only" → `IMPORT`, `ADDRESS OF`, `DEREF`
- "c++ compile failed" → toolchain/PATH diagnostics
- "check --strict examples" → use Babel-native strict snippets from Section 10

---

## 13) One-Line Model Context

Babel is a readable cross-target language with strict validation and seven code generators; answer with canonical Babel syntax, explicit type-safe guidance, portability boundaries, and docs-first evidence.

---

## 14) Explicit Babel Rule Catalog (Normative)

Use this section as the “must-follow” rule set when answering syntax or semantics questions.

### 14.1 Lexical and style-level rules

1. Babel examples should use uppercase keywords (`SET`, `DEFINE`, `IF`, etc.).
2. Use `COMMENT` for comments; do not use `//` as Babel comment syntax.
3. Code blocks are indentation-based and terminated with explicit `END ...` markers for structured blocks.
4. String literals can be quoted with single or double quotes; examples should prefer double quotes.

### 14.2 Assignment and variables

5. Variable assignment syntax is `SET name TO expr`.
6. Typed assignment syntax is `SET name: type TO expr`.
7. Indexed assignment syntax is `SET arr[index] TO expr`.
8. Attribute assignment in class methods uses `SET self.field TO expr` (or `this.field`).
9. `ADD expr TO name` is valid for incremental update patterns.

### 14.3 Types

10. Core scalar types: `int`, `float`, `string`, `bool`.
11. Collection type syntax: `array[T]`.
12. Function no-value return type is `void`.
13. Cross-target code should prefer explicit annotations for params, returns, and complex locals.

### 14.4 Functions and calls

14. Function declaration starts with `DEFINE` and ends with `END FUNCTION`.
15. Return syntax is `RETURN expr`.
16. No-arg function call syntax is `CALL fn`.
17. Single-arg call syntax is `CALL fn WITH arg`.
18. Multi-arg call syntax is `CALL fn WITH a AND b [AND c ...]`.
19. No-arg method call syntax is `CALL obj.method`.
20. Method call with args syntax is `CALL obj.method WITH arg1 [AND arg2 ...]`.

### 14.5 Control flow

21. Conditional starts with `IF cond` and ends with `END IF`.
22. Optional branch forms are `ELSE IF cond` and `ELSE`.
23. While-loop syntax is `WHILE cond ... END WHILE`.
24. For-loop syntax is `FOR var IN iterable ... END FOR`.
25. Loop control statements are `BREAK` and `CONTINUE`.

### 14.6 Operators and expressions

26. Equality operator is `=` (not `==`) in Babel conditions.
27. Other comparisons: `!=`, `>`, `>=`, `<`, `<=`.
28. Logical operators are `AND`, `OR`, `NOT`.
29. Arithmetic operators: `+`, `-`, `*`, `/`, `%`.
30. `LENGTH OF expr` is valid expression syntax.
31. `RANGE start TO end [STEP step]` is valid range syntax.
32. Range semantics are inclusive of both endpoints.

### 14.7 Arrays/lists

33. Array literal syntax is `[v1, v2, ...]`.
34. Append syntax is `APPEND expr TO arr`.
35. Index read syntax is `arr[index]` in expressions.
36. Length query syntax is `LENGTH OF arr`.

### 14.8 Classes and objects

37. Class declaration starts with `CLASS Name` and ends with `END CLASS`.
38. Object construction syntax is `NEW Name WITH ...` (or `NEW Name` for no args).
39. Methods are declared using `DEFINE` inside class blocks.
40. Method bodies may use either `self.field` or `this.field`.

### 14.9 Portable memory helpers

41. Buffer allocation syntax is `CALL MEM_NEW WITH size`.
42. Read syntax is `CALL MEM_GET WITH buf AND idx`.
43. Write syntax is `CALL MEM_SET WITH buf AND idx AND value`.
44. Length syntax is `CALL MEM_LEN WITH buf`.

### 14.10 Runtime-only features and portability

45. `IMPORT module` is Python-runtime-only.
46. `ADDRESS OF` and `DEREF` are Python-runtime-only.
47. `IMPORT BABEL ... AS ...` is Python-runtime-only runtime module loading.
48. Runtime-only features should be rejected or refactored for non-Python targets.

### 14.11 Validation and diagnostics

49. `check` performs parse + semantic checks.
50. `check --strict` adds stricter diagnostics.
51. `check --strict` examples include undefined-variable reads and unreachable statements.

### 14.12 Targeting/runtime

52. Core Babel compilation targets are: python, js, ts, java, rust, c, cpp.
53. C/C++ compile errors are often toolchain/PATH issues, distinct from Babel syntax correctness.
54. In answers, separate Babel-language issues from target runtime/toolchain issues.
