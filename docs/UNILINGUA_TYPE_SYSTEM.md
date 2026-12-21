# Unilingua Type System Guide

## Overview

Unilingua now includes a comprehensive type system that maps to native types in all 7 target languages. This enables:

1. **Type Safety** - Catch type mismatches at compile time
2. **Better Code Generation** - Statically-typed languages (TypeScript, Java, Rust) generate correct type annotations
3. **Explicit Type Declarations** - Optional but recommended for complex programs
4. **Automatic Type Inference** - Types are inferred from values when not explicitly declared

## Base Types

Unilingua defines five base types that map to native types in each language:

### `int` - Integer Numbers
Maps to:
- Python: `int`
- JavaScript: `number` (Note: JS doesn't distinguish int/float)
- TypeScript: `number`
- Java: `int`
- Rust: `i32`
- C: `int`
- C++: `int`

Example:
```unilingua
SET count: int TO 5
SET sum: int TO 0
```

### `string` - Text Strings
Maps to:
- Python: `str`
- JavaScript: `string`
- TypeScript: `string`
- Java: `String`
- Rust: `String`
- C: `char*`
- C++: `std::string`

Example:
```unilingua
SET message: string TO "Hello, World"
SET name: string TO "Unilingua"
```

### `bool` - Boolean Values
Maps to:
- Python: `bool`
- JavaScript: `boolean`
- TypeScript: `boolean`
- Java: `boolean`
- Rust: `bool`
- C: `bool`
- C++: `bool`

Example:
```unilingua
SET flag: bool TO true
SET is_ready: bool TO false
```

### `float` - Floating Point Numbers
Maps to:
- Python: `float`
- JavaScript: `number`
- TypeScript: `number`
- Java: `double`
- Rust: `f64`
- C: `double`
- C++: `double`

Example:
```unilingua
SET pi: float TO 3.14159
SET ratio: float TO 0.5
```

### `array[T]` - Arrays of Type T
Maps to:
- Python: `list[T]`
- JavaScript: `T[]`
- TypeScript: `T[]`
- Java: `T[]`
- Rust: `Vec<T>`
- C: `IntList` (special struct)
- C++: `std::vector<T>`

Example:
```unilingua
SET numbers: array[int] TO [1, 2, 3, 4, 5]
SET names: array[string] TO ["Alice", "Bob", "Charlie"]
SET flags: array[bool] TO [true, false, true]
```

## Function Type Declarations

Functions can have typed parameters and return types:

### Syntax
```unilingua
DEFINE function_name(param1: type1, param2: type2) -> return_type
    COMMENT function body
END FUNCTION
```

### Examples

**Function returning int:**
```unilingua
DEFINE add(a: int, b: int) -> int
    RETURN a + b
END FUNCTION
```

**Function returning string:**
```unilingua
DEFINE greet(name: string) -> string
    RETURN "Hello, " + name
END FUNCTION
```

**Function with array parameter:**
```unilingua
DEFINE sum_array(numbers: array[int]) -> int
    SET total: int TO 0
    FOR num IN numbers
        SET total TO total + num
    END FOR
    RETURN total
END FUNCTION
```

**Function with multiple typed parameters:**
```unilingua
DEFINE create_label(text: string, count: int) -> string
    SET result: string TO text + ": " + count
    RETURN result
END FUNCTION
```

## The annotation contract

A written annotation is **enforced**, not advisory and not coercive, on the
interpreter and every target:

- `int` accepts only whole numbers — `1.5` and `1.0` are both errors.
- `float` accepts decimals and whole numbers (the one widening).
- `number` accepts either: it is the whole-or-decimal type of `int ** int`,
  whose exponent can turn negative (`2 ** -1` is `0.5`) or stay whole and
  exact (`3 ** 34`). Before 0.3.0, `number` was a synonym for `float`.
- `string` accepts only text, `bool` only `true`/`false` (not `1`),
  `array[T]` only a list whose every element satisfies `T`, and a class
  name only instances of that class.
- Checks run at assignment (including later reassignments), parameter
  binding, `RETURN`, `append`, and index stores. A function declared to
  return a value that ends without `RETURN` is an error.
- `unilingua check --strict` reports mismatches it can prove from the text;
  the rest fail while running, identically on every target.

Positions, range bounds/steps, and MEM sizes/positions/values follow the
same rule: they must be whole numbers, and a decimal — even `1.0` — is an
error everywhere, never a truncation.

A `number` value remembers whether it is whole or decimal on every
target. JavaScript and TypeScript, whose plain numbers cannot tell `3`
from `3.0`, carry `number`-typed values as a tagged pair; plain
`int`/`float` programs generate plain JS numbers and pay nothing for it.
So `n: number = 3.0` followed by `x: int = n` is an error everywhere, as
is passing that `n` to an `int` parameter, appending it to an
`array[int]`, using it as a list position, range bound or MEM size, or
returning it from an `int` function. `[1, 2.0]` is an `array[number]`
whose elements keep their identity individually.

A written `array[T]` annotation puts its element contract on the list
object, not on the variable name. Aliases stay aliases — `ys = xs`, then
`append 3 to ys`, is visible through `xs` — and mutation through any
alias, parameter, class field or nested list is checked against `T`.
Converting to a wider element type (`array[int]` into `array[float]` or
`array[number]`, nested equivalents included) copies the list at
assignment, parameter and return boundaries, so mutating the converted
list never changes the original.

`sum(xs)`, `min(xs)`/`max(xs)` and variadic `min(a, b, c)` are checked
builtins on every target: a whole-number sum that overflows is an error,
and `min`/`max` of an empty list is an error. `sorted(xs)` and the
Python-style casts `str`/`int`/`float`/`bool` remain interpreter and
Python-target only, and other targets refuse them with a message naming
the feature.

## Variable Type Annotations

You can optionally specify types when declaring variables:

### Syntax
```unilingua
SET variable_name: type TO initial_value
```

### Examples

```unilingua
COMMENT Explicit type declarations
SET age: int TO 25
SET name: string TO "Alice"
SET PI: float TO 3.14159
SET active: bool TO true
SET scores: array[int] TO [95, 87, 92, 88]

COMMENT Without type - inferred from value
SET x TO 10              COMMENT inferred as int
SET message TO "Hello"   COMMENT inferred as string
SET list TO [1, 2, 3]    COMMENT inferred as array[int]
SET flag TO true         COMMENT inferred as bool
```

## Type Inference Rules

When you don't specify a type, Unilingua infers it from the assigned value:

| Expression | Inferred Type | Example |
|-----------|---------------|---------|
| `5`, `-10`, `0` | `int` | `SET count TO 5` |
| `3.14`, `0.5`, `-2.5` | `float` | `SET ratio TO 0.5` |
| `"text"`, `'text'` | `string` | `SET name TO "Alice"` |
| `true`, `false` | `bool` | `SET flag TO true` |
| `[1, 2, 3]` | `array[int]` | `SET nums TO [1, 2, 3]` |
| `[1.5, 2.5]` | `array[float]` | `SET vals TO [1.5, 2.5]` |
| `variable` (unknown) | `int` (default) | `SET result TO x` |

## Best Practices

### 1. Use Explicit Types for Functions
Always specify parameter and return types for functions:

```unilingua
COMMENT Good - explicit types
DEFINE calculate(a: int, b: int) -> int
    RETURN a + b
END FUNCTION

COMMENT Avoid - implicit types
DEFINE calc(a, b)
    RETURN a + b
END FUNCTION
```

### 2. Use Explicit Types for Complex Variables
Declare types for complex operations, especially when returning values:

```unilingua
COMMENT Good - explicit type for function result
SET result: int TO CALL calculate WITH 10 AND 20

COMMENT Good - explicit type for string concatenation
SET message: string TO "Count: " + 42

COMMENT Avoid - relying on inference for complex expressions
SET x TO y + z
```

### 3. Be Consistent with Array Types
When creating arrays that will be passed to functions, use explicit types:

```unilingua
COMMENT Good - explicit array type
DEFINE process_numbers(nums: array[int]) -> int
    COMMENT implementation
END FUNCTION

SET my_numbers: array[int] TO [1, 2, 3]
SET sum TO CALL process_numbers WITH my_numbers
```

### 4. Use Types for Cross-Language Compilation
When compiling to statically-typed languages (TypeScript, Java, Rust), explicit types prevent compilation errors:

```unilingua
COMMENT This compiles correctly to all languages:
DEFINE format_output(prefix: string, count: int) -> string
    RETURN prefix + ": " + count
END FUNCTION

SET title: string TO "Total"
SET amount: int TO 42
SET output: string TO CALL format_output WITH title AND amount
PRINT output
```

## Type Compatibility Across Languages

### Python
- All types work smoothly
- Python's dynamic typing means type annotations are optional

### JavaScript
- `int` and `float` map to plain JS `number`; the whole-or-decimal
  `number` type maps to a tagged value so `3` and `3.0` stay distinct
- Whole numbers are exact to ±(2^53 − 1) and loudly refuse beyond it

### TypeScript
- Full type support with correct type annotations
- String return types now work correctly
- Type inference matches function signatures

### Java
- Strong type checking
- Type annotations ensure compilation
- Arrays need element types
- String functions work properly

### Rust
- Strict type system
- Type matching is enforced
- String operations use correct types
- Vector types work with proper element types

### C
- Type mapping to C native types
- Arrays use a generated `List_<elem>` struct per element type
- Strings are arena `char*` with copy-on-write growth: sharing retains,
  and only a uniquely-owned string grows in place

### C++
- Type mapping to C++ standard library
- Vectors used for arrays
- std::string used for strings

## Type System Architecture

### Type Classes
The type system consists of base type classes:
- `IntType` - Integer type
- `StringType` - String type
- `BoolType` - Boolean type
- `FloatType` - Float type
- `ArrayType` - Array of another type
- `VoidType` - No return value

### TypeSystem Class
Manages type conversions:
- `parse_type_string(type_str)` - Convert string to type object
- `infer_type(expr)` - Infer type from expression

### TypeContext Class
Tracks types during compilation:
- `set_variable(name, type)` - Record variable type
- `get_variable(name)` - Retrieve variable type
- `set_function(name, params, return_type)` - Record function signature

## Type System Benefits

1. **Better Error Messages** - Detect type mismatches early
2. **Correct Code Generation** - Statically-typed languages get proper annotations
3. **Performance** - Typed code can be optimized better
4. **Maintainability** - Explicit types serve as documentation
5. **Cross-Language Reliability** - Type safety across all 7 target languages

## Current Limitations

- JavaScript/TypeScript whole numbers stop at ±(2^53 − 1) with a loud
  error rather than full 64-bit range (no BigInt yet).
- Python `IMPORT`, pointers, slices, dictionaries, `sorted` and the
  Python-style casts work only in the interpreter and Python target.

## Example: Complete Type-Safe Program

```unilingua
COMMENT Type-safe Unilingua program with full type annotations

DEFINE calculate_average(numbers: array[int]) -> float
    SET sum: int TO 0
    SET count: int TO LENGTH OF numbers
    FOR num IN numbers
        SET sum TO sum + num
    END FOR
    RETURN sum / count
END FUNCTION

DEFINE format_result(label: string, value: float) -> string
    RETURN label + ": " + value
END FUNCTION

COMMENT Main program with explicit types
SET scores: array[int] TO [85, 90, 88, 92, 87]
SET average: float TO CALL calculate_average WITH scores
SET message: string TO CALL format_result WITH "Average Score" AND average
PRINT message
```

This program compiles correctly to all 7 languages with proper type checking and correct type annotations!
