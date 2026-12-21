# Unilingua Showcase

This directory demonstrates Unilingua language features from beginner to advanced.

## Structure

- `basic/` — foundational syntax
- `intermediate/` — functions, recursion, list processing, control-flow patterns
- `advanced/` — runtime-only Python features and Unilingua module imports
- `outputs/` — generated per-script output files
- `run_showcase.py` — executes every showcase script and writes separate output files

## Run all showcase scripts

From repo root:

`python showcase/run_showcase.py`

The runner will:

1. Discover all `.uni` scripts in `basic`, `intermediate`, and `advanced` (excluding `advanced/modules`).
2. Execute each script using interpreter `run` mode.
3. Write output to a unique file under `showcase/outputs/`.

## Output naming

A script like:

- `showcase/basic/01_hello.uni`

becomes:

- `showcase/outputs/basic__01_hello.out.txt`

## Included examples

### Basic
- `01_hello.uni`
- `02_variables_math.uni`
- `03_conditionals_loops.uni`

### Intermediate
- `01_functions_recursion.uni`
- `02_lists_processing.uni`
- `03_control_flow_patterns.uni`

### Advanced
- `01_runtime_python_features.uni`
- `02_unilingua_module_imports.uni`
- `03_typed_cross_target_style.uni`
- `04_cross_target_algorithms.uni`
- `05_module_data_pipeline.uni`
- `06_pointer_driven_state.uni`
- `07_oop_memory_patterns.uni`
- `modules/math_tools.uni` (support module)
- `modules/data_tools.uni` (support module)
