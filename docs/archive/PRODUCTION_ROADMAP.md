# Babel Production Roadmap

This roadmap turns Babel from a transpiler/interpreter prototype into a production language platform with:

- Python-equivalent ergonomics and ecosystem access
- Rust-class runtime performance for hot paths
- Cross-target reliability and predictable semantics

## North-star goals

1. **Language completeness**: rich stdlib, modules/packages, errors, collections, iterators, classes/structs, async/concurrency.
2. **Runtime speed**: optimize interpreter, then JIT/AOT path via Rust/LLVM backend.
3. **Safety and tooling**: static analysis, formatter/linter, debugger hooks, LSP, package manager.
4. **Portability**: deterministic behavior across Python/JS/TS/Java/Rust/C/C++ backends.

## Phase 1 (in progress): Correctness + semantic safety

- ✅ Parser/runtime support for Python interop: `IMPORT ... [AS ...]`
- ✅ Pointer-style runtime references: `ADDRESS OF`, `DEREF`, `SET DEREF ...`
- ✅ Compile gating for Python-runtime-only features on non-Python targets
- ✅ Semantic validator for function existence + arity mismatch
- ⏭️ Next in this phase:
  - lexical scoping rules and shadowing diagnostics
  - typed error classes with source spans
  - strict mode (`--strict`) for undefined variable diagnostics

## Phase 2: Module system + package boundaries

- Add Babel-native module import syntax (`IMPORT BABEL mypkg.util AS util`)
- Resolver for local files, package roots, and versioned dependencies
- Cyclic import detection and module cache
- Public/private exports
- Reproducible package lock metadata

## Phase 3: Type system and inference

- Expand types: `float`, `list[T]`, `dict[K,V]`, `option[T]`, `result[T,E]`
- Gradual typing with inference and optional annotations
- Type checker pass separated from parser/runtime
- Generic functions and data structures

## Phase 4: Performance architecture (Rust-first)

- Build a language-agnostic IR from AST
- Implement optimizing passes:
  - constant folding
  - dead-code elimination
  - loop simplification
  - inline small functions
- Rust backend generation from IR for AOT binaries
- Optional LLVM backend for aggressive optimization
- Profile-guided optimization hooks

## Phase 5: Python ecosystem compatibility

- Stable Python interop ABI:
  - call Python modules/functions safely
  - convert Babel ↔ Python data structures
  - exception translation
- Sandbox policies for import/eval safety profiles
- Optional CPython extension bridge for calling Babel from Python

## Phase 6: Tooling for universal adoption

- Babel formatter, linter, and static analyzer
- LSP server (completion, diagnostics, go-to-definition, rename)
- Test runner and benchmark harness
- Package manager + registry workflow
- Versioned language spec and compatibility matrix

## Immediate engineering priorities

1. Add strict semantic checks (undefined vars, unreachable code warnings).
2. Introduce module resolver abstraction and source map spans.
3. Split monolithic `babel_interpreter.py` into parser, semantic, runtime, generators.
4. Add benchmark suite (fib/loops/collections/interop) with CI trend tracking.
5. Start IR design doc and Rust backend spike.

## Success metrics

- Zero known silent miscompilations in conformance suite
- <5% variance in deterministic output across supported targets for core subset
- Significant speedup on hot numeric benchmarks vs current interpreter
- Passing integration tests for Python-interop scenarios
- Stable language spec with semantic versioning
