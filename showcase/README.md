# Babel Showcase

This directory demonstrates Babel language features from beginner to advanced.

## Structure

- `basic/` — foundational syntax
- `intermediate/` — functions, recursion, list processing, control-flow patterns
- `advanced/` — runtime-only Python features and Babel module imports
- `outputs/` — generated per-script output files
- `run_showcase.py` — executes every showcase script and writes separate output files

## Run all showcase scripts

From repo root:

`python showcase/run_showcase.py`

The runner will:

1. Discover all `.bbl` scripts in `basic`, `intermediate`, and `advanced` (excluding `advanced/modules`).
2. Execute each script using interpreter `run` mode.
3. Write output to a unique file under `showcase/outputs/`.

## Output naming

A script like:

- `showcase/basic/01_hello.bbl`

becomes:

- `showcase/outputs/basic__01_hello.out.txt`

## Included examples

### Basic
- `01_hello.bbl`
- `02_variables_math.bbl`
- `03_conditionals_loops.bbl`

### Intermediate
- `01_functions_recursion.bbl`
- `02_lists_processing.bbl`
- `03_control_flow_patterns.bbl`

### Advanced
- `01_runtime_python_features.bbl`
- `02_babel_module_imports.bbl`
- `03_typed_cross_target_style.bbl`
- `04_cross_target_algorithms.bbl`
- `05_module_data_pipeline.bbl`
- `06_pointer_driven_state.bbl`
- `07_oop_memory_patterns.bbl`
- `modules/math_tools.bbl` (support module)
- `modules/data_tools.bbl` (support module)
