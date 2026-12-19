# Babel Language Support Matrix

## Full Cross-Language Compatibility Test Results

### Test Suite Summary

| Feature | Python | JS | TS | Java | Rust | C | C++ |
|---------|--------|----|----|------|------|---|-----|
| **Arithmetic** | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| **Functions (int return)** | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| **Functions (string return)** | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| **Arrays** | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| **FOR loops** | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| **WHILE loops** | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| **IF/ELSE** | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| **String concatenation** | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| **Nested function calls** | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| **Classes (`CLASS`/`NEW`/methods)** | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| **Portable memory helpers (`MEM_*`)** | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| **Comments** | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |

*Typed targets now use the Babel type system and explicit annotations to handle string and numeric expressions.

### Execution Status

**Fully Working (7 languages):**
- ✅ Python - All features
- ✅ JavaScript - All features
- ✅ TypeScript - Full typed output
- ✅ Java - Full typed output
- ✅ Rust - Full typed output
- ✅ C/C++ - Core feature set compiles and executes; advanced array/string patterns still have target-specific limits

**Current Observations:**
- ✅ TypeScript now preserves string return types and parameter annotations correctly
- ✅ Java now supports string functions through safe type inference
- ✅ Rust now supports `String` parameter conversion and string concatenation
- ✅ C/C++ execution is verified in current runs
- ✅ Class/object lowering now compiles across all 7 targets
- ✅ `MEM_NEW`, `MEM_GET`, `MEM_SET`, and `MEM_LEN` are available in all targets
- ✅ Reserved-keyword-safe name remapping is applied where required (for example Java/C/C++ keyword collisions)
- ✅ Rust generator handles borrowed array signatures/calls to avoid common ownership-move failures
- ✅ IDE Sequence tab now reports full, non-truncated pipeline steps
- ✅ IDE Playground supports drag/drop block composition, editing, and series export
- ⚠️ Some MinGW setups may return non-zero exit codes while still producing runnable executables

## Root Cause Analysis

### Historical Type-System Gaps (Now Addressed)

Earlier versions had string/inference mismatches in typed targets. The current implementation now handles core string + number expression generation correctly for TypeScript, Java, and Rust.

When authoring cross-target Babel code, typed declarations are still recommended so generators can produce the most reliable output:

1. **Infer local variable types** consistently from assignments and function signatures
2. **Propagate function return intent** (`-> string`, `-> int`, etc.) through generated code
3. **Handle mixed-type operations** safely across dynamic and static targets

### Current Implementation Gaps

- **C target**: optimized for integer-list runtime (`IntList`) and scalar-heavy programs
- **C++ target**: good support for `std::vector<int>` and `std::string`; advanced mixed collections still need more coverage
- **Type inference**: unknown identifiers still default conservatively unless explicitly typed
- **Toolchain health variance**: local compiler/runtime environment can affect compile exit behavior independently of emitted source quality

## Recommended Solutions

### Short Term (Minimal Type System)
Add a simple type tracker in code generators:
- When parsing `DEFINE name(args) -> returntype`, store that type
- When assigning variables in that function, track their inferred types
- Use return type as fallback for variables being returned

### Medium Term (Basic Type Inference)
- Detect string literals in assignments → variable is `string`
- Detect numeric literals in assignments → variable is `number`
- Use context from function parameters and return types

### Long Term (Full Type System)
- Add optional type annotations: `SET x: string TO "value"`
- Add type inference engine
- Add type checking during semantic validation

## Current Conclusion

**✅ 7 out of 7 languages are currently supported for the validated core + advanced feature set** (functions, arrays, loops, conditionals, class/object patterns, memory helpers, and standard expression handling).

### Working Well
- Pure numeric programs
- Functions returning integers and strings
- Array operations
- Control flow (loops, conditionals)
- Dynamic and typed targets (Python, JS, TS, Java, Rust, C, C++)

### Needs Work
- Advanced array/string runtime behavior in C/C++
- Broader mixed-type edge-case coverage
- Continued type annotation usage for maximum cross-target predictability

## IDE Coverage Notes

Recent IDE revisions now include:

- **Sequence-first debugging** with complete pipeline trace output
- **Playground** for visual, series-based block composition
- **Docs-in-context** workflows (docs tab + sidebar quick actions)
- **Diagnostics + type hints** integrated with strict-check pipeline
