# Cross Lang Example

This folder contains an extensive Unilingua script with a terminal-style UI flow and a helper that compiles it to all Unilingua-supported targets.

## Files

- `cross_lang_tui_showcase.uni` — main extensive Unilingua TUI-style showcase script
- `cross_lang_runtime_plus.uni` — runtime-only superpowers demo (Python mode)
- `compile_all_targets.py` — compiles the `.uni` script into all target languages
- `modules/runtime_tools.uni` — helper Unilingua module for runtime demo
- `generated/` — output folder for generated sources

## Compile to all supported languages

From repository root:

- `python "cross lang example/compile_all_targets.py"`

Generated outputs:

- Python (`.py`)
- JavaScript (`.js`)
- TypeScript (`.ts`)
- Java (`.java`)
- Rust (`.rs`)
- C (`.c`)
- C++ (`.cpp`)

## Notes

- This script intentionally focuses on **cross-target-compatible features** so it can compile everywhere.
- Python-runtime-only features (`IMPORT`, `IMPORT UNILINGUA`, `ADDRESS OF`, `DEREF`) are excluded from this specific example because those are not portable across all targets.
- Use `python unilingua_interpreter.py "cross lang example/cross_lang_runtime_plus.uni" run` to execute the runtime-only superpowers demo.
