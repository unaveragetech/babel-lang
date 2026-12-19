# Cross Lang Example

This folder contains an extensive Babel script with a terminal-style UI flow and a helper that compiles it to all Babel-supported targets.

## Files

- `cross_lang_tui_showcase.bbl` — main extensive Babel TUI-style showcase script
- `cross_lang_runtime_plus.bbl` — runtime-only superpowers demo (Python mode)
- `compile_all_targets.py` — compiles the `.bbl` script into all target languages
- `modules/runtime_tools.bbl` — helper Babel module for runtime demo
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
- Python-runtime-only features (`IMPORT`, `IMPORT BABEL`, `ADDRESS OF`, `DEREF`) are excluded from this specific example because those are not portable across all targets.
- Use `python babel_interpreter.py "cross lang example/cross_lang_runtime_plus.bbl" run` to execute the runtime-only superpowers demo.
